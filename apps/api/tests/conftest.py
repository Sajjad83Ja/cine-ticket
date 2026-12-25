from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        db_path=tmp_path / "test.db",
        web_dist=tmp_path / "no-web-dist",
        sweep_interval_seconds=0,
    )


@pytest.fixture()
def app(settings: Settings):
    seed(settings)
    application = create_app(settings)
    with TestClient(application) as client:
        application.state.client = client
        yield application


@pytest.fixture()
def client(app):
    return app.state.client


def register(client: TestClient, email: str, display_name: str = "کاربر تست", password: str = "password-123"):
    r = client.post(
        "/api/auth/register",
        json={"display_name": display_name, "email": email, "password": password},
    )
    assert r.status_code == 201, r.text
    return r.json()["user"]


@pytest.fixture()
def user_a(client: TestClient) -> dict:
    return register(client, "sara@example.com", "سارا محمدی")


def backdate_hold(settings: Settings, hold_id: str, seconds: int = 5) -> None:
    """Simulate TTL elapse: move both the hold and its locks' expires_at into the past."""
    import sqlite3
    from datetime import datetime, timedelta, timezone

    past = (datetime.now(timezone.utc) - timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute("UPDATE holds SET expires_at = ? WHERE id = ?", (past, hold_id))
        conn.execute("UPDATE seat_locks SET expires_at = ? WHERE hold_id = ?", (past, hold_id))
        conn.commit()


@pytest.fixture()
def future_showtime_id(client: TestClient) -> int:
    movies = client.get("/api/movies").json()["movies"]
    detail = client.get(f"/api/movies/{movies[0]['id']}").json()
    assert detail["upcoming_showtimes"], "seed must create upcoming showtimes"
    return detail["upcoming_showtimes"][0]["id"]


@pytest.fixture()
def other_client(app):
    """A second server-side TestClient with its own cookie jar (a different browser)."""
    with TestClient(app) as c:
        yield c
