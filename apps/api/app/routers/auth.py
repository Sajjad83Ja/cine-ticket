from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from .. import schemas
from ..config import Settings
from ..deps import get_current_user, get_settings
from ..security import COOKIE_NAME
from ..services import auth as auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=settings.session_ttl_seconds,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    response.headers["Cache-Control"] = "no-store"


@router.post("/register", status_code=201)
def register(data: schemas.RegisterRequest, response: Response, settings: Settings = Depends(get_settings)):
    user, token = auth_service.register(settings, data)
    _set_session_cookie(response, token, settings)
    return {"user": user}


@router.post("/login")
def login(data: schemas.LoginRequest, response: Response, settings: Settings = Depends(get_settings)):
    user, token = auth_service.login(settings, data)
    _set_session_cookie(response, token, settings)
    return {"user": user}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, settings: Settings = Depends(get_settings)):
    auth_service.logout(settings, request.cookies.get(COOKIE_NAME))
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    response.headers["Cache-Control"] = "no-store"


@router.get("/me")
def me(response: Response, user: dict = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    return {"user": user}
