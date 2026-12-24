from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .config import Settings
from .errors import ApiError, not_found
from .logs import log_event
from .routers import auth, bookings, holds, movies, showtimes
from .seed import seed_if_empty


# CSP tuned for the built SPA: Vite emits external module scripts only (no inline script),
# fonts/posters are self-hosted, React/GSAP set inline style attributes, and three.js
# GLTFLoader loads embedded textures/workers via blob: URLs.
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self'; connect-src 'self' blob: data:; "
    "worker-src 'self' blob:; media-src 'self' blob:; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": CSP,
}


def _error_response(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or {}}})


async def _sweep_loop(settings: Settings) -> None:
    while True:
        await asyncio.sleep(settings.sweep_interval_seconds)
        await asyncio.to_thread(db.sweep, settings)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    db.init_db(settings)
    db.sweep(settings)
    if settings.seed_on_startup:
        seed_if_empty(settings)
    task = None
    if settings.sweep_interval_seconds > 0:
        task = asyncio.create_task(_sweep_loop(settings))
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="CineTicket API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        log_event("api_error", path=request.url.path, status=exc.status, code=exc.code)
        return _error_response(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        loc = [str(x) for x in first.get("loc", []) if x not in ("body", "path", "query")]
        field = loc[-1] if loc else None
        msg = first.get("msg", "Invalid request")
        message = f"{field} is invalid" if field else "Invalid request"
        details = {"field": field} if field else {}
        return _error_response(400, "VALIDATION_ERROR", message, details)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return _error_response(404, "NOT_FOUND", "Not found")
        if exc.status_code == 405:
            return _error_response(405, "VALIDATION_ERROR", "Method not allowed")
        return _error_response(exc.status_code, "VALIDATION_ERROR", "Request failed")

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # No stack traces in responses; details go to the server log only.
        log_event("internal_error", path=request.url.path, error=type(exc).__name__)
        return _error_response(500, "INTERNAL_ERROR", "Internal server error")

    @app.middleware("http")
    async def _csrf_content_type(request: Request, call_next):
        # CSRF stance (architecture §7): mutating API requests with a body must be JSON.
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/"):
            content_type = request.headers.get("content-type", "")
            has_body = request.headers.get("content-length", "0") not in ("", "0") or "transfer-encoding" in request.headers
            if has_body and not content_type.startswith("application/json"):
                return _error_response(400, "VALIDATION_ERROR", "Content-Type must be application/json")
        return await call_next(request)

    @app.middleware("http")
    async def _security_headers(request: Request, call_next):
        # Registered last so it wraps every response, including CSRF rejections and error envelopes.
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    app.include_router(auth.router)
    app.include_router(movies.router)
    app.include_router(showtimes.router)
    app.include_router(holds.router)
    app.include_router(bookings.router)

    @app.get("/api/health", tags=["health"])
    def health():
        return {"status": "ok"}

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise not_found("Not found")
        dist: Path = app.state.settings.web_dist
        if dist.is_dir():
            root = dist.resolve()
            candidate = (root / full_path).resolve()
            if full_path and candidate.is_file() and root in candidate.parents:
                return FileResponse(candidate)
            index = root / "index.html"
            if index.is_file():
                return FileResponse(index)
        raise not_found("Not found")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
