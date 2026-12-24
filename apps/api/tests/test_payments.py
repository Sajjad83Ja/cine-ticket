from __future__ import annotations

import re
import sqlite3

from fastapi.testclient import TestClient

from .conftest import backdate_hold, register

TICKET_RE = re.compile(r"^CT-[A-HJ-NP-Z2-9]{6}$")


def _make_hold(client, showtime_id: int, seat_ids: list[str]) -> dict:
    r = client.post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": seat_ids})
    assert r.status_code == 201, r.text
    return r.json()


def test_pay_success_creates_booking(client, future_showtime_id):
    register(client, "pay@example.com")
    hold = _make_hold(client, future_showtime_id, ["R3-S7", "R7-S2"])

    r = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert r.status_code == 201
    assert r.headers["cache-control"] == "no-store"
    booking = r.json()
    assert len(booking["id"]) == 32
    assert TICKET_RE.match(booking["ticket_code"])
    assert booking["status"] == "confirmed"
    assert booking["total"] == 300000
    assert booking["movie"]["title"]
    assert booking["movie"]["poster_url"].startswith("/posters/")
    assert booking["showtime"]["id"] == future_showtime_id
    assert booking["showtime"]["hall"] == "سالن اصلی"
    assert [s["seat_id"] for s in booking["seats"]] == ["R3-S7", "R7-S2"]

    # seats become sold on the seat map; hold is paid with booking_id
    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()["seats"]
    by_id = {s["seat_id"]: s for s in seats}
    assert by_id["R3-S7"]["state"] == "sold" and by_id["R7-S2"]["state"] == "sold"

    got_hold = client.get(f"/api/holds/{hold['id']}").json()
    assert got_hold["status"] == "paid" and got_hold["booking_id"] == booking["id"]

    # GET booking (owner) and list
    r = client.get(f"/api/bookings/{booking['id']}")
    assert r.status_code == 200 and r.json()["ticket_code"] == booking["ticket_code"]
    assert r.headers["cache-control"] == "no-store"
    listing = client.get("/api/bookings").json()["bookings"]
    assert [b["id"] for b in listing] == [booking["id"]]

    # empty body also means success
    hold2 = _make_hold(client, future_showtime_id, ["R1-S1"])
    r = client.post(f"/api/holds/{hold2['id']}/pay")
    assert r.status_code == 201
    assert TICKET_RE.match(r.json()["ticket_code"])


def test_ticket_codes_unique_and_newest_first(client, future_showtime_id):
    register(client, "many@example.com")
    created = []
    for i in range(4):
        hold = _make_hold(client, future_showtime_id, [f"R2-S{i + 1}"])
        r = client.post(f"/api/holds/{hold['id']}/pay", json={"simulate_failure": False})
        assert r.status_code == 201
        created.append(r.json())
    codes = [b["ticket_code"] for b in created]
    assert len(set(codes)) == len(codes)
    assert all(TICKET_RE.match(c) for c in codes)
    listing = client.get("/api/bookings").json()["bookings"]
    assert len(listing) == 4
    # newest first: the last created booking appears first
    assert listing[0]["id"] == created[-1]["id"]


def test_pay_validation_bad_flag(client, future_showtime_id):
    register(client, "badflag@example.com")
    hold = _make_hold(client, future_showtime_id, ["R5-S5"])
    for body in ({"simulate_failure": "yes"}, {"simulate_failure": 1}, {"simulate_failure": None}):
        r = client.post(f"/api/holds/{hold['id']}/pay", json=body)
        assert r.status_code == 400, body
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"
        assert r.json()["error"]["details"]["field"] == "simulate_failure"
    # hold still active and payable after validation failures
    assert client.get(f"/api/holds/{hold['id']}").json()["status"] == "active"
    assert client.post(f"/api/holds/{hold['id']}/pay", json={}).status_code == 201


def test_pay_simulated_failure_releases_seats(client, settings, future_showtime_id):
    register(client, "fail@example.com")
    hold = _make_hold(client, future_showtime_id, ["R3-S7", "R7-S2"])
    r = client.post(f"/api/holds/{hold['id']}/pay", json={"simulate_failure": True})
    assert r.status_code == 402
    err = r.json()["error"]
    assert err["code"] == "PAYMENT_FAILED"
    assert err["details"]["hold_id"] == hold["id"]
    assert err["details"]["released_seats"] == ["R3-S7", "R7-S2"]

    assert client.get(f"/api/holds/{hold['id']}").json()["status"] == "failed"
    seats = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()["seats"]
    by_id = {s["seat_id"]: s for s in seats}
    assert by_id["R3-S7"]["state"] == "available" and by_id["R7-S2"]["state"] == "available"

    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM seat_locks").fetchone()[0] == 0

    # re-booking works after failure (AC-44)
    assert client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R3-S7"]}).status_code == 201

    # paying a failed hold again -> HOLD_EXPIRED
    r = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "HOLD_EXPIRED"


def test_pay_expired_hold_409(client, settings, future_showtime_id):
    register(client, "exp@example.com")
    hold = _make_hold(client, future_showtime_id, ["R6-S6"])
    backdate_hold(settings, hold["id"], seconds=1)
    r = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "HOLD_EXPIRED"
    assert r.json()["error"]["details"]["hold_id"] == hold["id"]
    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM seat_locks").fetchone()[0] == 0


def test_pay_released_hold_409_expired(client, future_showtime_id):
    register(client, "relpay@example.com")
    hold = _make_hold(client, future_showtime_id, ["R6-S7"])
    assert client.delete(f"/api/holds/{hold['id']}").status_code == 200
    r = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "HOLD_EXPIRED"


def test_pay_already_paid_409_idempotent(client, settings, future_showtime_id):
    register(client, "twice@example.com")
    hold = _make_hold(client, future_showtime_id, ["R4-S1"])
    first = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert first.status_code == 201
    booking_id = first.json()["id"]

    r = client.post(f"/api/holds/{hold['id']}/pay", json={})
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "HOLD_ALREADY_PAID"
    assert err["details"]["booking_id"] == booking_id
    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1

    # releasing a paid hold is also rejected
    r = client.delete(f"/api/holds/{hold['id']}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "HOLD_ALREADY_PAID"
    assert r.json()["error"]["details"]["booking_id"] == booking_id


def test_booking_ownership_and_404(client, app, future_showtime_id):
    register(client, "bowner@example.com")
    hold = _make_hold(client, future_showtime_id, ["R4-S2"])
    booking = client.post(f"/api/holds/{hold['id']}/pay", json={}).json()

    with TestClient(app) as other:
        register(other, "bintruder@example.com")
        assert other.get(f"/api/bookings/{booking['id']}").status_code == 404
        assert other.get("/api/bookings").json()["bookings"] == []

    assert client.get("/api/bookings/" + "f" * 32).status_code == 404
    assert client.get("/api/bookings/not-a-valid-id").status_code == 400
    assert client.get("/api/holds/not-a-valid-id").status_code == 400


def test_pay_requires_owner_404(client, app, future_showtime_id):
    register(client, "powner@example.com")
    hold = _make_hold(client, future_showtime_id, ["R4-S3"])
    with TestClient(app) as other:
        register(other, "pintruder@example.com")
        r = other.post(f"/api/holds/{hold['id']}/pay", json={})
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert client.get(f"/api/holds/{hold['id']}").json()["status"] == "active"
