from __future__ import annotations

import json

from ..config import Settings
from ..db import read_conn, utc_now

_SHOWTIME_COUNTS = (
    "SELECT st.id, st.movie_id, st.hall, st.starts_at, m.title AS movie_title, m.poster_url AS movie_poster_url, "
    "(SELECT COUNT(*) FROM booking_seats bs WHERE bs.showtime_id = st.id) AS sold, "
    "(SELECT COUNT(*) FROM seat_locks sl WHERE sl.showtime_id = st.id AND sl.expires_at > ?) AS held "
    "FROM showtimes st JOIN movies m ON m.id = st.movie_id "
)


def _seat_bounds(conn) -> tuple[int, int, int]:
    row = conn.execute("SELECT COUNT(*) AS n, MIN(price) AS lo, MAX(price) AS hi FROM seats").fetchone()
    return row["n"], row["lo"], row["hi"]


def _showtime_payload(row, now: str, total: int, price_min: int, price_max: int) -> dict:
    sold = row["sold"]
    held = row["held"]
    return {
        "id": row["id"],
        "movie_id": row["movie_id"],
        "hall": row["hall"],
        "starts_at": row["starts_at"],
        "is_past": row["starts_at"] <= now,
        "total_seats": total,
        "available_seats": max(0, total - sold - held),
        "held_seats": held,
        "sold_seats": sold,
        "price_min": price_min,
        "price_max": price_max,
    }


def list_movies(settings: Settings) -> list[dict]:
    with read_conn(settings) as conn:
        rows = conn.execute(
            "SELECT id, slug, title, genre, duration_minutes, rating, poster_url FROM movies ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def movie_detail(settings: Settings, movie_id: int) -> dict | None:
    now = utc_now()
    with read_conn(settings) as conn:
        movie = conn.execute("SELECT * FROM movies WHERE id = ?", (movie_id,)).fetchone()
        if movie is None:
            return None
        total, price_min, price_max = _seat_bounds(conn)
        rows = conn.execute(
            _SHOWTIME_COUNTS + "WHERE st.movie_id = ? AND st.starts_at > ? ORDER BY st.starts_at ASC",
            (now, movie_id, now),
        ).fetchall()
    upcoming = []
    for row in rows:
        summary = _showtime_payload(row, now, total, price_min, price_max)
        # MovieDetail's showtime items omit the movie_* fields of ShowtimeDetail.
        upcoming.append(summary)
    return {
        "id": movie["id"],
        "slug": movie["slug"],
        "title": movie["title"],
        "synopsis": movie["synopsis"],
        "director": movie["director"],
        "cast": json.loads(movie["cast_json"]),
        "genre": movie["genre"],
        "duration_minutes": movie["duration_minutes"],
        "rating": movie["rating"],
        "poster_url": movie["poster_url"],
        "upcoming_showtimes": upcoming,
    }


def showtime_detail(settings: Settings, showtime_id: int) -> dict | None:
    now = utc_now()
    with read_conn(settings) as conn:
        row = conn.execute(_SHOWTIME_COUNTS + "WHERE st.id = ?", (now, showtime_id)).fetchone()
        if row is None:
            return None
        total, price_min, price_max = _seat_bounds(conn)
    detail = _showtime_payload(row, now, total, price_min, price_max)
    detail["movie_title"] = row["movie_title"]
    detail["movie_poster_url"] = row["movie_poster_url"]
    return detail


def seat_map(settings: Settings, showtime_id: int, user: dict | None) -> dict | None:
    now = utc_now()
    with read_conn(settings) as conn:
        st = conn.execute(_SHOWTIME_COUNTS + "WHERE st.id = ?", (now, showtime_id)).fetchone()
        if st is None:
            return None
        rows = conn.execute(
            "SELECT s.id, s.row_no, s.seat_no, s.tier, s.price, "
            "bs.seat_id IS NOT NULL AS is_sold, sl.hold_id AS lock_hold_id, sl.user_id AS lock_user_id "
            "FROM seats s "
            "LEFT JOIN booking_seats bs ON bs.showtime_id = ? AND bs.seat_id = s.id "
            "LEFT JOIN seat_locks sl ON sl.showtime_id = ? AND sl.seat_id = s.id AND sl.expires_at > ? "
            "ORDER BY s.row_no, s.seat_no",
            (showtime_id, showtime_id, now),
        ).fetchall()

    seats = []
    sold = held = 0
    for r in rows:
        if r["is_sold"]:
            state = "sold"
            sold += 1
        elif r["lock_hold_id"]:
            state = "held"
            held += 1
        else:
            state = "available"
        held_by_me = bool(state == "held" and user and r["lock_user_id"] == user["id"])
        seats.append({
            "seat_id": r["id"],
            "row": r["row_no"],
            "seat": r["seat_no"],
            "tier": r["tier"],
            "price": r["price"],
            "state": state,
            "held_by_me": held_by_me,
            "hold_id": r["lock_hold_id"] if held_by_me else None,
        })

    total = len(seats)
    prices = [s["price"] for s in seats]
    detail = _showtime_payload(st, now, total, min(prices) if prices else 0, max(prices) if prices else 0)
    detail["movie_title"] = st["movie_title"]
    detail["movie_poster_url"] = st["movie_poster_url"]
    return {
        "showtime": detail,
        "server_time": now,
        "rows": 8,
        "seats_per_row": 10,
        "seats": seats,
    }
