from __future__ import annotations

import socket
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import uvicorn

from .conftest import backdate_hold

from app.main import create_app
from app.seed import seed

from .conftest import backdate_hold


def _free_port_socket() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    return sock


@pytest.fixture()
def live_server(settings):
    """Real uvicorn server on an ephemeral port so threads make truly concurrent HTTP calls."""
    seed(settings)
    app = create_app(settings)
    sock = _free_port_socket()
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="on"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.02)
    assert server.started, "uvicorn did not start"
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()


def _future_showtime(base_url: str) -> int:
    movies = httpx.get(f"{base_url}/api/movies").json()["movies"]
    detail = httpx.get(f"{base_url}/api/movies/{movies[0]['id']}").json()
    return detail["upcoming_showtimes"][0]["id"]


def _new_user_client(base_url: str, email: str) -> httpx.Client:
    c = httpx.Client(base_url=base_url, timeout=30)
    r = c.post("/api/auth/register", json={"display_name": "کاربر", "email": email, "password": "password-123"})
    assert r.status_code == 201, r.text
    return c


def _race(n: int, fn):
    """Run fn(i) in n threads aligned on a barrier; returns list of results."""
    barrier = threading.Barrier(n)

    def wrapped(i: int):
        barrier.wait()
        return fn(i)

    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(wrapped, range(n)))


def test_concurrent_hold_same_seat_exactly_one_wins(live_server):
    showtime_id = _future_showtime(live_server)
    clients = [_new_user_client(live_server, f"racer{i}@example.com") for i in range(10)]

    def attempt(i: int):
        r = clients[i].post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": ["R5-S5"]})
        return r.status_code, r.json()

    results = _race(10, attempt)
    for c in clients:
        c.close()

    codes = [status for status, _ in results]
    assert codes.count(201) == 1, codes
    assert codes.count(409) == 9, codes
    for status, body in results:
        if status == 409:
            assert body["error"]["code"] == "SEAT_TAKEN"
            assert body["error"]["details"]["conflicting_seats"] == ["R5-S5"]

    # exactly one lock row exists for the seat
    with httpx.Client(base_url=live_server) as guest:
        seats = guest.get(f"/api/showtimes/{showtime_id}/seats").json()["seats"]
    assert next(s for s in seats if s["seat_id"] == "R5-S5")["state"] == "held"


def test_concurrent_pay_different_seats_both_succeed(live_server):
    showtime_id = _future_showtime(live_server)
    a = _new_user_client(live_server, "pa@example.com")
    b = _new_user_client(live_server, "pb@example.com")
    ha = a.post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": ["R2-S2"]})
    hb = b.post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": ["R2-S3"]})
    assert ha.status_code == 201 and hb.status_code == 201
    hold_ids = [ha.json()["id"], hb.json()["id"]]
    clients = [a, b]

    results = _race(2, lambda i: clients[i].post(f"/api/holds/{hold_ids[i]}/pay", json={}))
    a.close()
    b.close()
    assert [r.status_code for r in results] == [201, 201]
    assert results[0].json()["ticket_code"] != results[1].json()["ticket_code"]


def test_concurrent_pay_race_on_expired_reheld_seat(live_server, settings):
    """AC-42: hold expired and re-held, then both pay concurrently -> exactly one booking."""
    showtime_id = _future_showtime(live_server)
    a = _new_user_client(live_server, "racea@example.com")
    b = _new_user_client(live_server, "raceb@example.com")
    hold_a = a.post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": ["R6-S1"]}).json()

    # expire A's hold (backdate hold + its lock), so B can hold the same seat
    backdate_hold(settings, hold_a["id"])
    hold_b = b.post("/api/holds", json={"showtime_id": showtime_id, "seat_ids": ["R6-S1"]})
    assert hold_b.status_code == 201, hold_b.text
    hold_b = hold_b.json()

    clients = [a, b]
    hold_ids = [hold_a["id"], hold_b["id"]]
    results = _race(2, lambda i: clients[i].post(f"/api/holds/{hold_ids[i]}/pay", json={}))
    a.close()
    b.close()

    statuses = sorted(r.status_code for r in results)
    assert statuses == [201, 409], [r.text for r in results]
    loser = next(r for r in results if r.status_code == 409)
    assert loser.json()["error"]["code"] in ("HOLD_EXPIRED", "SEAT_TAKEN")
    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM booking_seats WHERE showtime_id = ? AND seat_id = 'R6-S1'", (showtime_id,)
        ).fetchone()[0] == 1


def test_defensive_booking_seats_conflict_returns_409(live_server, settings, future_showtime_id):
    """Force the booking_seats PK guard: A's expired hold is revived after B booked the seat."""
    a = _new_user_client(live_server, "defa@example.com")
    b = _new_user_client(live_server, "defb@example.com")
    hold_a = a.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R6-S2"]}).json()

    backdate_hold(settings, hold_a["id"])
    hold_b = b.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R6-S2"]}).json()
    r = b.post(f"/api/holds/{hold_b['id']}/pay", json={})
    assert r.status_code == 201

    # revive A's hold to bypass the status check and reach the booking_seats PK guard
    future = (datetime.now(timezone.utc) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute("UPDATE holds SET status = 'active', expires_at = ? WHERE id = ?", (future, hold_a["id"]))
        conn.commit()
    r = a.post(f"/api/holds/{hold_a['id']}/pay", json={})
    a.close()
    b.close()
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "SEAT_TAKEN"
    assert r.json()["error"]["details"]["conflicting_seats"] == ["R6-S2"]
    with sqlite3.connect(settings.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1
