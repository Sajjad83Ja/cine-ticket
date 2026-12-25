from __future__ import annotations

import sqlite3

from .conftest import register


def test_register_login_logout_me(client, settings):
    r = client.post(
        "/api/auth/register",
        json={"display_name": "  سارا محمدی ", "email": "  Sara@Example.COM ", "password": "password-123"},
    )
    assert r.status_code == 201
    user = r.json()["user"]
    assert user["email"] == "sara@example.com"
    assert user["display_name"] == "سارا محمدی"
    assert "password" not in user and "password_hash" not in user

    # password stored as an argon2id hash, never plaintext
    with sqlite3.connect(settings.db_path) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE email = ?", ("sara@example.com",)).fetchone()
    assert row[0].startswith("$argon2id$")
    assert "password-123" not in row[0]

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "sara@example.com"

    # session row stores only the SHA-256 hash of the token, never the raw token
    token = client.cookies.get("ct_session")
    assert token and len(token) >= 32
    with sqlite3.connect(settings.db_path) as conn:
        hashes = [r[0] for r in conn.execute("SELECT token_hash FROM sessions").fetchall()]
    assert token not in hashes
    assert len(hashes) == 1 and len(hashes[0]) == 64

    client.cookies.clear()
    # login (case-insensitive email)
    r = client.post("/api/auth/login", json={"email": "SARA@example.com", "password": "password-123"})
    assert r.status_code == 200
    assert r.json()["user"]["id"] == user["id"]
    assert "ct_session" in client.cookies
    assert client.get("/api/auth/me").status_code == 200

    # logout is idempotent, clears cookie and invalidates server-side session
    r = client.post("/api/auth/logout")
    assert r.status_code == 204
    assert "Max-Age=0" in r.headers["set-cookie"] or "max-age=0" in r.headers["set-cookie"].lower()
    r = client.post("/api/auth/logout")
    assert r.status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/bookings").status_code == 401


def test_me_without_session_401(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHENTICATED"


def test_duplicate_email_409(client):
    register(client, "dup@example.com")
    r = client.post("/api/auth/register", json={"display_name": "B", "email": "DUP@example.com", "password": "password-123"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_register_validation(client):
    bad = [
        {"display_name": "", "email": "x@example.com", "password": "password-123"},
        {"display_name": "A", "email": "not-an-email", "password": "password-123"},
        {"display_name": "A", "email": "x@example.com", "password": "short"},
        {"display_name": "A", "email": "x@example.com"},
    ]
    for payload in bad:
        r = client.post("/api/auth/register", json=payload)
        assert r.status_code == 400, payload
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_generic_invalid_credentials(client):
    register(client, "known@example.com")
    r1 = client.post("/api/auth/login", json={"email": "known@example.com", "password": "wrong-password"})
    r2 = client.post("/api/auth/login", json={"email": "unknown@example.com", "password": "wrong-password"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["error"]["code"] == r2.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert r1.json()["error"]["message"] == r2.json()["error"]["message"]


def test_login_throttle_429(client):
    register(client, "throttle@example.com")
    for _ in range(10):
        r = client.post("/api/auth/login", json={"email": "throttle@example.com", "password": "wrong-password"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": "throttle@example.com", "password": "password-123"})
    assert r.status_code == 429
    err = r.json()["error"]
    assert err["code"] == "RATE_LIMITED"
    assert err["details"]["retry_after_seconds"] >= 1

    # a different email is not affected
    register(client, "other@example.com")
    client.cookies.clear()
    r = client.post("/api/auth/login", json={"email": "other@example.com", "password": "password-123"})
    assert r.status_code == 200


def test_success_resets_failure_counter(client):
    register(client, "reset@example.com")
    client.cookies.clear()
    for _ in range(9):
        client.post("/api/auth/login", json={"email": "reset@example.com", "password": "wrong-password"})
    r = client.post("/api/auth/login", json={"email": "reset@example.com", "password": "password-123"})
    assert r.status_code == 200
    for _ in range(9):
        r = client.post("/api/auth/login", json={"email": "reset@example.com", "password": "wrong-password"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"email": "reset@example.com", "password": "password-123"})
    assert r.status_code == 200
