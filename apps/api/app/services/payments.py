from __future__ import annotations

import secrets
import sqlite3
import uuid

from ..config import Settings
from ..db import connect, purge, read_conn, utc_now
from ..errors import ApiError, not_found
from ..logs import log_event
from ..schemas import MAX_HOLD_SEATS
from .holds import seat_taken

# A-Z minus I, O; digits 2-9 (contract pattern ^CT-[A-HJ-NP-Z2-9]{6}$).
TICKET_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TICKET_RETRIES = 8

_BOOKING_SELECT = (
    "SELECT b.id, b.ticket_code, b.total, b.created_at, b.user_id, "
    "st.id AS showtime_id, st.hall, st.starts_at, m.id AS movie_id, m.title, m.poster_url "
    "FROM bookings b JOIN showtimes st ON st.id = b.showtime_id JOIN movies m ON m.id = st.movie_id "
)


def _generate_ticket_code() -> str:
    return "CT-" + "".join(secrets.choice(TICKET_ALPHABET) for _ in range(6))


def booking_payload(conn: sqlite3.Connection, booking_id: str) -> dict | None:
    row = conn.execute(_BOOKING_SELECT + "WHERE b.id = ?", (booking_id,)).fetchone()
    if row is None:
        return None
    seats = conn.execute(
        "SELECT s.id AS seat_id, s.row_no AS row, s.seat_no AS seat, s.tier, s.price "
        "FROM booking_seats bs JOIN seats s ON s.id = bs.seat_id "
        "WHERE bs.booking_id = ? ORDER BY s.row_no, s.seat_no",
        (booking_id,),
    ).fetchall()
    return {
        "id": row["id"],
        "ticket_code": row["ticket_code"],
        "status": "confirmed",
        "created_at": row["created_at"],
        "total": row["total"],
        "movie": {"id": row["movie_id"], "title": row["title"], "poster_url": row["poster_url"]},
        "showtime": {"id": row["showtime_id"], "hall": row["hall"], "starts_at": row["starts_at"]},
        "seats": [dict(s) for s in seats],
    }


def pay_hold(settings: Settings, user: dict, hold_id: str, simulate_failure: bool) -> dict:
    # Explicit transaction control (instead of write_tx) because the failure/expiry branches
    # commit state (status failed/expired, locks released) and *then* return a 4xx error.
    conn = connect(settings)
    try:
        conn.execute("BEGIN IMMEDIATE")
        now = utc_now()
        purge(conn, now)

        row = conn.execute(
            "SELECT h.*, st.starts_at AS showtime_starts_at FROM holds h "
            "JOIN showtimes st ON st.id = h.showtime_id WHERE h.id = ? AND h.user_id = ?",
            (hold_id, user["id"]),
        ).fetchone()
        if row is None:
            conn.execute("ROLLBACK")
            raise not_found("Hold not found")

        if row["status"] == "paid":
            b = conn.execute("SELECT id FROM bookings WHERE hold_id = ?", (hold_id,)).fetchone()
            conn.execute("ROLLBACK")
            raise ApiError(409, "HOLD_ALREADY_PAID", "Hold is already paid", {"booking_id": b["id"] if b else None})

        if row["status"] != "active" or row["expires_at"] <= now:
            conn.execute("DELETE FROM seat_locks WHERE hold_id = ?", (hold_id,))
            if row["status"] == "active":
                conn.execute("UPDATE holds SET status = 'expired' WHERE id = ?", (hold_id,))
            conn.execute("COMMIT")
            raise ApiError(409, "HOLD_EXPIRED", "Hold has expired", {"hold_id": hold_id})

        # Contract v1.0.1: a started showtime is not bookable, even with an active hold.
        if row["showtime_starts_at"] <= now:
            conn.execute("DELETE FROM seat_locks WHERE hold_id = ?", (hold_id,))
            conn.execute("UPDATE holds SET status = 'expired' WHERE id = ?", (hold_id,))
            conn.execute("COMMIT")
            raise ApiError(
                409, "SHOWTIME_PAST", "This showtime has already started", {"showtime_id": row["showtime_id"]}
            )

        seats = conn.execute(
            "SELECT s.id, s.row_no, s.seat_no, s.tier, s.price FROM hold_seats hs "
            "JOIN seats s ON s.id = hs.seat_id WHERE hs.hold_id = ? ORDER BY s.row_no, s.seat_no",
            (hold_id,),
        ).fetchall()
        seat_ids = [s["id"] for s in seats]

        if simulate_failure:
            conn.execute("DELETE FROM seat_locks WHERE hold_id = ?", (hold_id,))
            conn.execute("UPDATE holds SET status = 'failed' WHERE id = ?", (hold_id,))
            conn.execute("COMMIT")
            log_event("payment_failed", user_id=user["id"], hold_id=hold_id)
            raise ApiError(
                402,
                "PAYMENT_FAILED",
                "Payment failed; seats were released",
                {"hold_id": hold_id, "released_seats": seat_ids},
            )

        if len(seats) > MAX_HOLD_SEATS:
            conn.execute("ROLLBACK")
            raise ApiError(
                409,
                "HOLD_LIMIT_EXCEEDED",
                "At most 6 seats can be booked",
                {"hold_seats": len(seats), "max_seats": MAX_HOLD_SEATS},
            )

        booking_id = uuid.uuid4().hex
        for attempt in range(TICKET_RETRIES):
            code = _generate_ticket_code()
            try:
                conn.execute(
                    "INSERT INTO bookings (id, user_id, showtime_id, hold_id, total, ticket_code, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (booking_id, user["id"], row["showtime_id"], hold_id, row["total"], code, now),
                )
                break
            except sqlite3.IntegrityError as exc:
                if "ticket_code" in str(exc) and attempt < TICKET_RETRIES - 1:
                    continue
                if "ticket_code" in str(exc):
                    conn.execute("ROLLBACK")
                    raise ApiError(500, "INTERNAL_ERROR", "Could not allocate a unique ticket code")
                conn.execute("ROLLBACK")
                raise

        try:
            conn.executemany(
                "INSERT INTO booking_seats (showtime_id, seat_id, booking_id) VALUES (?, ?, ?)",
                [(row["showtime_id"], sid, booking_id) for sid in seat_ids],
            )
        except sqlite3.IntegrityError:
            # Defensive final guard (AC-42): a confirmed booking already owns one of these seats.
            conn.execute("ROLLBACK")
            marks = ",".join("?" * len(seat_ids))
            with read_conn(settings) as read:
                conflict_rows = read.execute(
                    f"SELECT seat_id FROM booking_seats WHERE showtime_id = ? AND seat_id IN ({marks})",
                    (row["showtime_id"], *seat_ids),
                ).fetchall()
            conflicting = sorted(r["seat_id"] for r in conflict_rows) or seat_ids
            log_event("payment_conflict", user_id=user["id"], hold_id=hold_id)
            raise seat_taken(conflicting)

        conn.execute("DELETE FROM seat_locks WHERE hold_id = ?", (hold_id,))
        conn.execute("UPDATE holds SET status = 'paid' WHERE id = ?", (hold_id,))
        payload = booking_payload(conn, booking_id)
        conn.execute("COMMIT")
        log_event("booking_confirmed", user_id=user["id"], booking_id=booking_id)
        return payload
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def list_bookings(settings: Settings, user: dict) -> list[dict]:
    with read_conn(settings) as conn:
        rows = conn.execute(
            "SELECT id FROM bookings WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
            (user["id"],),
        ).fetchall()
        return [booking_payload(conn, r["id"]) for r in rows]


def get_booking(settings: Settings, user: dict, booking_id: str) -> dict:
    with read_conn(settings) as conn:
        row = conn.execute(_BOOKING_SELECT + "WHERE b.id = ? AND b.user_id = ?", (booking_id, user["id"])).fetchone()
        if row is None:
            raise not_found("Booking not found")
        return booking_payload(conn, booking_id)
