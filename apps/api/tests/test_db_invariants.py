from __future__ import annotations

import sqlite3
import uuid

import pytest

from .conftest import backdate_hold, register


def _insert_booking(conn: sqlite3.Connection, user_id: int, showtime_id: int, seat_id: str, code: str) -> str:
    booking_id = uuid.uuid4().hex
    hold_id = uuid.uuid4().hex
    conn.execute(
        "INSERT INTO holds (id, user_id, showtime_id, status, created_at, expires_at, total) "
        "VALUES (?, ?, ?, 'paid', '2026-01-01T00:00:00Z', '2026-01-01T00:10:00Z', 120000)",
        (hold_id, user_id, showtime_id),
    )
    conn.execute(
        "INSERT INTO bookings (id, user_id, showtime_id, hold_id, total, ticket_code, created_at) "
        "VALUES (?, ?, ?, ?, 120000, ?, '2026-01-01T00:05:00Z')",
        (booking_id, user_id, showtime_id, hold_id, code),
    )
    conn.execute(
        "INSERT INTO booking_seats (showtime_id, seat_id, booking_id) VALUES (?, ?, ?)",
        (showtime_id, seat_id, booking_id),
    )
    return booking_id


def test_direct_duplicate_booking_seat_fails_at_constraint(settings, future_showtime_id, client):
    """AC-43: a direct DB insert of a second confirmed booking for the same (showtime, seat) fails."""
    user = register(client, "sql@example.com")
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        _insert_booking(conn, user["id"], future_showtime_id, "R1-S1", "CT-SQLAAA")
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            _insert_booking(conn, user["id"], future_showtime_id, "R1-S1", "CT-SQLBBB")
        conn.rollback()
        assert conn.execute(
            "SELECT COUNT(*) FROM booking_seats WHERE showtime_id = ? AND seat_id = 'R1-S1'", (future_showtime_id,)
        ).fetchone()[0] == 1


def test_ticket_code_unique_constraint(settings, future_showtime_id, client):
    user = register(client, "sql2@example.com")
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        _insert_booking(conn, user["id"], future_showtime_id, "R1-S2", "CT-DUPAAA")
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            _insert_booking(conn, user["id"], future_showtime_id, "R1-S3", "CT-DUPAAA")
        conn.rollback()


def test_seat_locks_pk_allows_one_active_hold(settings, future_showtime_id, client):
    user = register(client, "sql3@example.com")
    with sqlite3.connect(settings.db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        h1, h2 = uuid.uuid4().hex, uuid.uuid4().hex
        for h in (h1, h2):
            conn.execute(
                "INSERT INTO holds (id, user_id, showtime_id, status, created_at, expires_at, total) "
                "VALUES (?, ?, ?, 'active', '2026-01-01T00:00:00Z', '2099-01-01T00:00:00Z', 120000)",
                (h, user["id"], future_showtime_id),
            )
        conn.execute(
            "INSERT INTO seat_locks (showtime_id, seat_id, hold_id, user_id, expires_at) "
            "VALUES (?, 'R2-S1', ?, ?, '2099-01-01T00:00:00Z')",
            (future_showtime_id, h1, user["id"]),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO seat_locks (showtime_id, seat_id, hold_id, user_id, expires_at) "
                "VALUES (?, 'R2-S1', ?, ?, '2099-01-01T00:00:00Z')",
                (future_showtime_id, h2, user["id"]),
            )
        conn.rollback()


def test_released_expired_failed_holds_never_block_rebooking(client, settings, future_showtime_id):
    """AC-44: only confirmed bookings hold the unique constraint; released/expired/failed don't block."""
    register(client, "rebook@example.com")

    # 1) released
    h = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S8"]}).json()
    assert client.delete(f"/api/holds/{h['id']}").status_code == 200
    assert client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S8"]}).status_code == 201
    # release that second hold too before moving on
    second = client.get(f"/api/showtimes/{future_showtime_id}/seats").json()
    seat = next(s for s in second["seats"] if s["seat_id"] == "R8-S8")
    assert seat["state"] == "held" and seat["hold_id"]
    assert client.delete(f"/api/holds/{seat['hold_id']}").status_code == 200

    # 2) failed payment
    h = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S8"]}).json()
    assert client.post(f"/api/holds/{h['id']}/pay", json={"simulate_failure": True}).status_code == 402
    h = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S8"]}).json()
    assert client.post(f"/api/holds/{h['id']}/pay", json={}).status_code == 201

    # 3) expired hold: backdate and verify a new hold + pay works
    h = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S9"]}).json()
    backdate_hold(settings, h["id"], seconds=1)
    h2 = client.post("/api/holds", json={"showtime_id": future_showtime_id, "seat_ids": ["R8-S9"]}).json()
    assert client.post(f"/api/holds/{h2['id']}/pay", json={}).status_code == 201

    bookings = client.get("/api/bookings").json()["bookings"]
    assert len(bookings) == 2
