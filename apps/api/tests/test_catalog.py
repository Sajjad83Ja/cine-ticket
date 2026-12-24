from __future__ import annotations

import sqlite3

from .conftest import register


def test_seat_map_has_80_seats_and_layout(client, future_showtime_id):
    r = client.get(f"/api/showtimes/{future_showtime_id}/seats")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["rows"] == 8 and body["seats_per_row"] == 10
    assert len(body["seats"]) == 80
    assert body["server_time"].endswith("Z")
    seats = body["seats"]
    assert seats[0]["seat_id"] == "R1-S1" and seats[-1]["seat_id"] == "R8-S10"
    assert all(s["state"] == "available" and s["held_by_me"] is False and s["hold_id"] is None for s in seats)
    assert all(s["tier"] == "standard" and s["price"] == 120000 for s in seats if s["row"] <= 6)
    assert all(s["tier"] == "vip" and s["price"] == 180000 for s in seats if s["row"] >= 7)
    st = body["showtime"]
    assert st["total_seats"] == 80 and st["available_seats"] == 80 and st["sold_seats"] == 0
    assert st["price_min"] == 120000 and st["price_max"] == 180000
    assert st["movie_title"]


def test_showtime_detail_and_seat_map_404_400(client):
    r = client.get("/api/showtimes/99999")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    r = client.get("/api/showtimes/abc/seats")
    assert r.status_code == 400 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    r = client.get("/api/showtimes/99999/seats")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_past_showtime_not_listed_and_is_past_flag(client, settings):
    with sqlite3.connect(settings.db_path) as conn:
        movie_id = conn.execute("SELECT id FROM movies ORDER BY id LIMIT 1").fetchone()[0]
        conn.execute(
            "INSERT INTO showtimes (movie_id, hall, starts_at) VALUES (?, 'سالن اصلی', '2020-01-01T12:00:00Z')",
            (movie_id,),
        )
        conn.commit()
        past_id = conn.execute("SELECT id FROM showtimes WHERE starts_at LIKE '2020-%'").fetchone()[0]

    detail = client.get(f"/api/movies/{movie_id}").json()
    assert all(s["id"] != past_id for s in detail["upcoming_showtimes"])

    r = client.get(f"/api/showtimes/{past_id}")
    assert r.status_code == 200 and r.json()["is_past"] is True

    seats = client.get(f"/api/showtimes/{past_id}/seats")
    assert seats.status_code == 200 and seats.json()["showtime"]["is_past"] is True


def test_seat_map_shows_held_by_me_and_sold(client, settings, future_showtime_id):
    user = register(client, "map@example.com")
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R3-S7"]})
    assert r.status_code == 201
    hold_id = r.json()["id"]

    body = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    seat = next(s for s in body["seats"] if s["seat_id"] == "R3-S7")
    assert seat["state"] == "held" and seat["held_by_me"] is True and seat["hold_id"] == hold_id
    assert body["showtime"]["held_seats"] == 1 and body["showtime"]["available_seats"] == 79

    # guest sees held without held_by_me / hold_id
    client.cookies.clear()
    guest = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    seat = next(s for s in guest["seats"] if s["seat_id"] == "R3-S7")
    assert seat["state"] == "held" and seat["held_by_me"] is False and seat["hold_id"] is None

    # another user also sees held, not theirs
    client.post("/api/auth/register", json={"display_name": "B", "email": "other@example.com", "password": "password-123"})
    other_view = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    seat = next(s for s in other_view["seats"] if s["seat_id"] == "R3-S7")
    assert seat["state"] == "held" and seat["held_by_me"] is False and seat["hold_id"] is None

    # mark a seat sold directly and verify the map
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO bookings (id, user_id, showtime_id, hold_id, total, ticket_code, created_at) "
            "VALUES ('b' || substr(hex(randomblob(15)),1,31), ?, ?, ?, 120000, 'CT-AAAAAA', '2026-01-01T00:00:00Z')",
            (user["id"], future_showtime_id, hold_id),
        )
        bid = conn.execute("SELECT id FROM bookings WHERE ticket_code='CT-AAAAAA'").fetchone()[0]
        conn.execute(
            "INSERT INTO booking_seats (showtime_id, seat_id, booking_id) VALUES (?, 'R1-S1', ?)",
            (future_showtime_id, bid),
        )
        conn.commit()
    sold_view = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    sold = next(s for s in sold_view["seats"] if s["seat_id"] == "R1-S1")
    assert sold["state"] == "sold" and sold["held_by_me"] is False
    assert sold_view["showtime"]["sold_seats"] == 1


def test_namespace_cleanup(client, settings):
    """Sanity: the imported register helper produces usable sessions."""
    u = register(client, "cleanup@example.com")
    assert u["id"] >= 1
    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1


HUGE = 10**30  # well beyond SQLite's signed 64-bit INTEGER


def test_huge_integer_ids_return_400_validation_error(client):
    """S1: out-of-range integer ids must be a 400 VALIDATION_ERROR envelope, never a 500."""
    for path in (f"/api/movies/{HUGE}", f"/api/showtimes/{HUGE}", f"/api/showtimes/{HUGE}/seats"):
        r = client.get(path)
        assert r.status_code == 400, (path, r.status_code, r.text)
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    # negative and non-numeric ids
    for path in (
        "/api/movies/-1",
        "/api/showtimes/-1",
        "/api/showtimes/-1/seats",
        "/api/movies/abc",
        "/api/showtimes/abc",
        "/api/showtimes/abc/seats",
    ):
        r = client.get(path)
        assert r.status_code == 400, (path, r.status_code, r.text)
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    # SQLite max int is in range (no overflow): simply not found
    for path in (f"/api/movies/{2**63 - 1}", f"/api/showtimes/{2**63 - 1}", f"/api/showtimes/{2**63 - 1}/seats"):
        r = client.get(path)
        assert r.status_code == 404, (path, r.status_code, r.text)
        assert r.json()["error"]["code"] == "NOT_FOUND"
