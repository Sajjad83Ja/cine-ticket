from __future__ import annotations

import sqlite3
import uuid

from ..config import Settings
from ..db import add_seconds, read_conn, utc_now, write_tx
from ..errors import ApiError, not_found, validation
from ..schemas import CreateHoldRequest, MAX_HOLD_SEATS, SEAT_ID_RE

_SEAT_COLS = "s.id AS seat_id, s.row_no AS row, s.seat_no AS seat, s.tier, s.price"


def seat_taken(seat_ids: list[str]) -> ApiError:
    return ApiError(
        409,
        "SEAT_TAKEN",
        "One or more seats are no longer available",
        {"conflicting_seats": seat_ids},
    )


def hold_payload(conn: sqlite3.Connection, row, now: str) -> dict:
    status = row["status"]
    if status == "active" and row["expires_at"] <= now:
        status = "expired"
    seats = conn.execute(
        f"SELECT {_SEAT_COLS} FROM hold_seats hs JOIN seats s ON s.id = hs.seat_id "
        "WHERE hs.hold_id = ? ORDER BY s.row_no, s.seat_no",
        (row["id"],),
    ).fetchall()
    booking_id = None
    if row["status"] == "paid":
        b = conn.execute("SELECT id FROM bookings WHERE hold_id = ?", (row["id"],)).fetchone()
        booking_id = b["id"] if b else None
    return {
        "id": row["id"],
        "showtime_id": row["showtime_id"],
        "status": status,
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "total": row["total"],
        "seats": [dict(s) for s in seats],
        "booking_id": booking_id,
    }


def _validate(data: CreateHoldRequest) -> list[str]:
    seat_ids = data.seat_ids
    unique = list(dict.fromkeys(seat_ids))
    # The >6 rule is a business rejection (409), checked before per-id schema validation.
    if len(unique) > MAX_HOLD_SEATS:
        raise ApiError(
            409,
            "HOLD_LIMIT_EXCEEDED",
            "At most 6 seats can be held",
            {"requested_seats": len(unique), "max_seats": MAX_HOLD_SEATS},
        )
    if not seat_ids or len(unique) != len(seat_ids) or not all(isinstance(s, str) and SEAT_ID_RE.match(s) for s in seat_ids):
        raise validation("seat_ids must contain 1 to 6 unique seat ids", "seat_ids")
    if data.showtime_id < 1:
        raise validation("showtime_id must be a positive integer", "showtime_id")
    return seat_ids


def create_hold(settings: Settings, user: dict, data: CreateHoldRequest) -> dict:
    seat_ids = _validate(data)

    with write_tx(settings) as conn:
        now = utc_now()
        st = conn.execute("SELECT id, starts_at FROM showtimes WHERE id = ?", (data.showtime_id,)).fetchone()
        if st is None:
            raise not_found("Showtime not found")
        if st["starts_at"] <= now:
            raise ApiError(409, "SHOWTIME_PAST", "This showtime has already started", {"showtime_id": data.showtime_id})

        marks = ",".join("?" * len(seat_ids))
        seat_rows = conn.execute(f"SELECT id, price FROM seats WHERE id IN ({marks})", seat_ids).fetchall()
        if len(seat_rows) != len(seat_ids):
            raise validation("seat_ids must contain 1 to 6 unique seat ids", "seat_ids")
        prices = {r["id"]: r["price"] for r in seat_rows}

        # Any sold seat, or any lock (including the caller's own), conflicts. All-or-nothing.
        conflicts = conn.execute(
            f"SELECT seat_id FROM booking_seats WHERE showtime_id = ? AND seat_id IN ({marks}) "
            f"UNION SELECT seat_id FROM seat_locks WHERE showtime_id = ? AND seat_id IN ({marks})",
            (data.showtime_id, *seat_ids, data.showtime_id, *seat_ids),
        ).fetchall()
        if conflicts:
            raise seat_taken(sorted(r["seat_id"] for r in conflicts))

        hold_id = uuid.uuid4().hex
        expires_at = add_seconds(now, settings.hold_ttl_seconds)
        total = sum(prices[s] for s in seat_ids)
        conn.execute(
            "INSERT INTO holds (id, user_id, showtime_id, status, created_at, expires_at, total) "
            "VALUES (?, ?, ?, 'active', ?, ?, ?)",
            (hold_id, user["id"], data.showtime_id, now, expires_at, total),
        )
        conn.executemany(
            "INSERT INTO hold_seats (hold_id, seat_id) VALUES (?, ?)",
            [(hold_id, s) for s in seat_ids],
        )
        try:
            conn.executemany(
                "INSERT INTO seat_locks (showtime_id, seat_id, hold_id, user_id, expires_at) VALUES (?, ?, ?, ?, ?)",
                [(data.showtime_id, s, hold_id, user["id"], expires_at) for s in seat_ids],
            )
        except sqlite3.IntegrityError:
            # PK collision: another writer took the seat between check and insert (defensive).
            raise seat_taken(seat_ids)

        row = conn.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        return hold_payload(conn, row, now)


def get_hold(settings: Settings, user: dict, hold_id: str) -> dict:
    with read_conn(settings) as conn:
        row = conn.execute("SELECT * FROM holds WHERE id = ? AND user_id = ?", (hold_id, user["id"])).fetchone()
        if row is None:
            raise not_found("Hold not found")
        return hold_payload(conn, row, utc_now())


def release_hold(settings: Settings, user: dict, hold_id: str) -> dict:
    with write_tx(settings) as conn:
        now = utc_now()
        row = conn.execute("SELECT * FROM holds WHERE id = ? AND user_id = ?", (hold_id, user["id"])).fetchone()
        if row is None:
            raise not_found("Hold not found")
        if row["status"] == "paid":
            b = conn.execute("SELECT id FROM bookings WHERE hold_id = ?", (hold_id,)).fetchone()
            raise ApiError(409, "HOLD_ALREADY_PAID", "Hold is already paid", {"booking_id": b["id"] if b else None})
        if row["status"] == "active" and row["expires_at"] > now:
            conn.execute("DELETE FROM seat_locks WHERE hold_id = ?", (hold_id,))
            conn.execute("UPDATE holds SET status = 'released' WHERE id = ?", (hold_id,))
        # Idempotent for released/expired/failed holds; write_tx's purge already handled expiry.
        row = conn.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        return hold_payload(conn, row, now)
