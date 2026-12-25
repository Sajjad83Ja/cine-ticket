from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_catalog_and_error_envelopes(client):
    movies = client.get("/api/movies").json()["movies"]
    assert len(movies) == 6
    assert [m["slug"] for m in movies] == [
        "neon-harbor",
        "paper-moons",
        "midnight-tram",
        "salt-and-star",
        "echo-of-the-hall",
        "the-last-projection",
    ]
    assert all(m["poster_url"] == f"/posters/{m['slug']}.svg" for m in movies)

    detail = client.get(f"/api/movies/{movies[0]['id']}").json()
    assert detail["director"]
    assert isinstance(detail["cast"], list) and detail["cast"]
    assert detail["upcoming_showtimes"]
    assert all(not s["is_past"] for s in detail["upcoming_showtimes"])

    # unknown movie -> JSON envelope 404
    r = client.get("/api/movies/99999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"

    # non-integer movie id -> 400 VALIDATION_ERROR envelope (not FastAPI 422)
    r = client.get("/api/movies/abc")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    # unknown /api/* -> JSON 404, never SPA html
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_spa_serving_and_fallback(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>spa</html>", encoding="utf-8")
    (dist / "assets").mkdir()
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")

    settings = Settings(db_path=tmp_path / "db.sqlite", web_dist=dist, sweep_interval_seconds=0)
    with TestClient(create_app(settings)) as c:
        r = c.get("/movies/1")
        assert r.status_code == 200 and "spa" in r.text
        r = c.get("/assets/app.js")
        assert r.status_code == 200 and "console.log" in r.text
        r = c.get("/api/nope")
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
        # path traversal stays inside dist
        r = c.get("/../secret.txt")
        assert r.status_code in (200, 404)
        assert "spa" in r.text or r.json()["error"]["code"] == "NOT_FOUND"


def test_no_store_headers_on_auth_and_holds(client):
    r = client.post("/api/auth/register", json={"display_name": "A", "email": "a@example.com", "password": "password-123"})
    assert r.status_code == 201
    assert r.headers["cache-control"] == "no-store"
    assert "ct_session=" in r.headers["set-cookie"]
    assert "HttpOnly" in r.headers["set-cookie"]
    assert "SameSite=lax" in r.headers["set-cookie"].lower().replace("samesite=lax", "SameSite=lax")
    assert r.headers["set-cookie"].lower().find("samesite=lax") != -1

    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"

    r = client.get("/api/bookings")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"


def test_csrf_requires_json_content_type(client):
    client.post("/api/auth/register", json={"display_name": "A", "email": "a@example.com", "password": "password-123"})
    r = client.post("/api/holds", content="showtime_id=1", headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_security_headers_on_api_spa_and_errors(tmp_path):
    """S4: baseline security headers on every response (API, SPA, errors, CSRF rejections)."""
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>spa</html>", encoding="utf-8")
    settings = Settings(db_path=tmp_path / "db.sqlite", web_dist=dist, sweep_interval_seconds=0)
    with TestClient(create_app(settings)) as c:
        for path in ("/api/health", "/", "/movies/1", "/api/movies/99999", "/api/nope", "/api/movies/abc"):
            r = c.get(path)
            assert r.headers["x-content-type-options"] == "nosniff", path
            assert r.headers["referrer-policy"] == "no-referrer", path
            assert r.headers["x-frame-options"] == "DENY", path
            csp = r.headers["content-security-policy"]
            assert "default-src 'self'" in csp and "script-src 'self'" in csp and "frame-ancestors 'none'" in csp

        # CSRF rejection path returns a response from middleware, not a route: headers still apply
        r = c.post("/api/holds", content="x=1", headers={"content-type": "application/x-www-form-urlencoded"})
        assert r.status_code == 400
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["x-frame-options"] == "DENY"
