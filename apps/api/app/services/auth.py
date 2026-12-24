from __future__ import annotations

import sqlite3

from ..config import Settings
from ..db import add_seconds, read_conn, utc_now, write_tx
from ..errors import ApiError
from ..logs import log_event, mask_email
from ..schemas import LoginRequest, RegisterRequest
from ..security import (
    hash_password,
    login_throttle,
    new_session_token,
    token_hash,
    verify_dummy,
    verify_password,
)


def _user(row) -> dict:
    return {"id": row["id"], "display_name": row["display_name"], "email": row["email"]}


def _create_session(conn: sqlite3.Connection, user_id: int, settings: Settings) -> str:
    token = new_session_token()
    now = utc_now()
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_hash(token), user_id, add_seconds(now, settings.session_ttl_seconds)),
    )
    return token


def register(settings: Settings, data: RegisterRequest) -> tuple[dict, str]:
    # Hash outside the write transaction so the DB lock is held for as short as possible.
    password_hash = hash_password(data.password)
    with write_tx(settings) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (email, display_name, password_hash) VALUES (?, ?, ?)",
                (data.email, data.display_name, password_hash),
            )
        except sqlite3.IntegrityError:
            log_event("register_conflict", email=mask_email(data.email))
            raise ApiError(409, "EMAIL_TAKEN", "Email is already registered")
        user_id = cur.lastrowid
        token = _create_session(conn, user_id, settings)
    log_event("register", user_id=user_id)
    return {"id": user_id, "display_name": data.display_name, "email": data.email}, token


def login(settings: Settings, data: LoginRequest) -> tuple[dict, str]:
    retry_after = login_throttle.retry_after(data.email)
    if retry_after is not None:
        log_event("login_rate_limited", email=mask_email(data.email))
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Too many failed login attempts; try again later",
            {"retry_after_seconds": retry_after},
        )

    with read_conn(settings) as conn:
        row = conn.execute(
            "SELECT id, display_name, email, password_hash FROM users WHERE email = ?",
            (data.email,),
        ).fetchone()

    if row is None:
        # Equalized timing: verify against a dummy hash so a missing email costs the same.
        verify_dummy(data.password)
        ok = False
    else:
        ok = verify_password(data.password, row["password_hash"])

    if not ok:
        login_throttle.record_failure(data.email)
        log_event("login_failed", email=mask_email(data.email))
        raise ApiError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    login_throttle.reset(data.email)
    with write_tx(settings) as conn:
        token = _create_session(conn, row["id"], settings)
    log_event("login", user_id=row["id"])
    return _user(row), token


def logout(settings: Settings, token: str | None) -> None:
    if not token:
        return
    with write_tx(settings) as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
