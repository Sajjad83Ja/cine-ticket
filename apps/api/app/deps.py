from __future__ import annotations

from fastapi import Depends, Request

from .config import Settings
from .db import read_conn, utc_now
from .errors import unauthenticated
from .security import COOKIE_NAME, token_hash


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_optional_user(request: Request, settings: Settings = Depends(get_settings)) -> dict | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    with read_conn(settings) as conn:
        row = conn.execute(
            "SELECT u.id, u.display_name, u.email FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?",
            (token_hash(token), utc_now()),
        ).fetchone()
    return dict(row) if row else None


def get_current_user(user: dict | None = Depends(get_optional_user)) -> dict:
    if user is None:
        raise unauthenticated()
    return user
