from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .conftest import backdate_hold, register


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def test_create_hold_ttl_total_and_get(client, future_showtime_id):
    register(client, "hold@example.com")
    r = client.post(
        "/api/holds",
        json={"showtime_id": future_showtime_id, "seat_ids": ["R3-S7", "R7-S2"]},
    )
    assert r.status_code == 201
    assert r.headers["cache-control"] == "no-store"
    hold = r.json()
    assert len(hold["id"]) == 32 and all(c in "0123456789abcdef" for c in hold["id"])
    assert hold["status"] == "active"
    assert hold["total"] == 120000 + 180000
    assert (_parse(hold["expires_at"]) - _parse(hold["created_at"])).total_seconds() == 600
    assert [s["seat_id"] for s in hold["seats"]] == ["R3-S7", "R7-S2"]
    assert hold["booking_id"] is None

    got = client.get(f"/api/holds/{hold['id']}")
    assert got.status_code == 200
    assert got.json()["id"] == hold["id"]
    assert got.headers["cache-control"] == "no-store"


def test_hold_validation(client, future_showtime_id):
    register(client, "val@example.com")
    cases = [
        {"showtime_id": future_showtime_id, "seat_ids": []},
        {"showtime_id": future_showtime_id, "seat_ids": ["R1-S1", "R1-S1"]},
        {"showtime_id": future_showtime_id, "seat_ids": ["R9-S1"]},
        {"showtime_id": future_showtime_id, "seat_ids": ["nope"]},
        {"showtime_id": future_showtime_id},
    ]
    for payload in cases:
        r = client.post("/api/holds", json=payload)
        assert r.status_code == 400, payload
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    r = client.post("/api/holds", json={"showtime_id": 99999, "seat_ids": ["R1-S1"]})
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_hold_requires_auth(client, future_showtime_id):
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R1-S1"]})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHENTICATED"
    assert client.get("/api/holds/" + "a" * 32).status_code == 401
    assert client.delete("/api/holds/" + "a" * 32).status_code == 401
    assert client.post("/api/holds/" + "a" * 32 + "/pay").status_code == 401
    assert client.get("/api/bookings").status_code == 401


def test_hold_limit_columns(client, future_showtime_id):
    register(client, "limit@example.com")
    seven = ["R1-S1", "R1-S2", "R1-S3", "R1-S4", "R1-S5", "R1-S6", "R1-S7"]
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": seven})
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "HOLD_LIMIT_EXCEEDED"
    assert err["details"] == {"requested_seats": 7, "max_seats": 6}

    # exactly 6 is allowed
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": seven[:6]})
    assert r.status_code == 201
    assert len(r.json()["seats"]) == 6


def test_showtime_past_hold_rejected(client, settings, future_showtime_id):
    register(client, "past@example.com")
    with sqlite3.connect(settings.db_path) as conn:
        movie_id = conn.execute("SELECT movie_id FROM showtimes WHERE id = ?", (future_showtime_id,)).fetchone()[0]
        conn.execute(
            "INSERT INTO showtimes (movie_id, hall, starts_at) VALUES (?, 'سالن اصلی', '2020-01-01T12:00:00Z')",
            (movie_id,),
        )
        conn.commit()
        past_id = conn.execute("SELECT id FROM showtimes WHERE starts_at LIKE '2020-%'").fetchone()[0]
    r = client.post("/api/holds", json={"showtime_id": past_id, "seat_ids": ["R1-S1"]})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "SHOWTIME_PAST"
    assert r.json()["error"]["details"]["showtime_id"] == past_id


def test_all_or_nothing_conflict_and_own_lock(client, future_showtime_id):
    register(client, "conflict@example.com")
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R7-S2"]})
    assert r.status_code == 201

    # one free + one held -> nothing held (all-or-nothing)
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R1-S1", "R7-S2"]})
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "SEAT_TAKEN"
    assert err["details"]["conflicting_seats"] == ["R7-S2"]

    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()["seats"]
    by_id = {s["seat_id"]: s for s in seats}
    assert by_id["R1-S1"]["state"] == "available"
    assert by_id["R7-S2"]["state"] == "held"

    # same user re-holding its own locked seat also conflicts (AC-24)
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R7-S2"]})
    assert r.status_code == 409
    assert r.json()["error"]["details"]["conflicting_seats"] == ["R7-S2"]


def test_hold_ttl_boundary_backdated(client, settings, future_showtime_id):
    register(client, "ttl@example.com")
    hold = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R2-S2"]}).json()

    # backdate expires_at to the past: effective status is expired on read, seat is free on the map
    backdate_hold(settings, hold["id"], seconds=1)

    got = client.get(f"/api/holds/{hold['id']}").json()
    assert got["status"] == "expired"

    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()["seats"]
    seat = next(s for s in seats if s["seat_id"] == "R2-S2")
    assert seat["state"] == "available" and seat["held_by_me"] is False

    # pay -> 409 HOLD_EXPIRED, and the new holder can take the seat
    r = client.post(f"/api/holds/{hold['id']}/pay")
    assert r.status_code == 409 and r.json()["error"]["code"] == "HOLD_EXPIRED"

    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R2-S2"]})
    assert r.status_code == 201


def test_release_idempotent_and_seats_free(client, future_showtime_id):
    register(client, "release@example.com")
    hold = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R3-S1"]}).json()

    r = client.delete(f"/api/holds/{hold['id']}")
    assert r.status_code == 200
    assert r.json()["status"] == "released"

    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()["seats"]
    assert next(s for s in seats if s["seat_id"] == "R3-S1")["state"] == "available"

    # idempotent
    r = client.delete(f"/api/holds/{hold['id']}")
    assert r.status_code == 200 and r.json()["status"] == "released"

    # seat can be re-held immediately (AC-44)
    r = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R3-S1"]})
    assert r.status_code == 201


def test_ownership_404_for_other_user(client, app, future_showtime_id):
    from fastapi.testclient import TestClient

    register(client, "owner@example.com")
    hold = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R4-S4"]}).json()

    with TestClient(app) as other:
        register(other, "intruder@example.com")
        assert other.get(f"/api/holds/{hold['id']}").status_code == 404
        assert other.delete(f"/api/holds/{hold['id']}").status_code == 404
        assert other.post(f"/api/holds/{hold['id']}/pay").status_code == 404
        assert other.get("/api/holds/" + "0" * 32).status_code == 404


def test_hold_huge_showtime_id_400_validation_error(client, future_showtime_id):
    """S1: an out-of-range showtime_id is a 400 VALIDATION_ERROR envelope, never a 500."""
    register(client, "huge@example.com")
    r = client.post("/api/holds", json={"showtime_id": 10**30, "seat_ids": ["R5-S5"]})
    assert r.status_code == 400, r.text
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["details"]["field"] == "showtime_id"

    for bad in ("abc", 0, -5, 2**63):
        r = client.post("/api/holds", json={"showtime_id": bad, "seat_ids": ["R5-S5"]})
        assert r.status_code == 400, (bad, r.status_code, r.text)
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    # SQLite max int is in range (no overflow): no such showtime -> 404 NOT_FOUND
    r = client.post("/api/holds", json={"showtime_id": 2**63 - 1, "seat_ids": ["R5-S5"]})
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"

    # nothing was held
    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    assert seats["showtime"]["held_seats"] == 0
