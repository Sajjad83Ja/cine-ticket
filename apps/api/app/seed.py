from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from . import db
from .config import Settings

HALL = "سالن اصلی"
ROWS = 8
SEATS_PER_ROW = 10
STANDARD_PRICE = 120000
VIP_PRICE = 180000
SHOWTIME_DAYS = 3
SHOWTIME_HOURS_LOCAL = (18, 21)

# Iran has no DST since 2022, so Asia/Tehran is a fixed UTC+03:30.
TEHRAN_OFFSET = timedelta(hours=3, minutes=30)

# (slug, title, synopsis, director, cast, genre, duration_minutes, rating)
MOVIES = [
    (
        "neon-harbor",
        "بندر نئون",
        "داستان یک تعمیرکار رادیو در بندری بارانی که پیامی از سال ۱۹۷۹ دریافت می‌کند.",
        "مریم آذر",
        ["سامان راد", "نیلوفر کیانی", "آرش توکلی"],
        "درام",
        118,
        4.6,
    ),
    (
        "paper-moons",
        "ماه‌های کاغذی",
        "دو خواهر در یک کارگاه کاغذسازی قدیمی رازهای خانوادگی را کشف می‌کنند.",
        "بهرام نیک‌پور",
        ["شیوا امینی", "لیلا فرهمند", "کیان مرادی"],
        "علمی-تخیلی",
        104,
        4.2,
    ),
    (
        "midnight-tram",
        "تراموای نیمه‌شب",
        "راننده‌ی تراموایی در آخرین سفر شبانه با مسافری روبه‌رو می‌شود که آینده‌اش را می‌داند.",
        "پویا شریفی",
        ["آرش توکلی", "مهسا رستمی"],
        "معمایی",
        112,
        4.4,
    ),
    (
        "salt-and-star",
        "نمک و ستاره",
        "گروهی از بازیگران دوره‌گرد در کویر برای اجرای یک‌شبه‌ای آماده می‌شوند.",
        "زهرا قاسمی",
        ["نیلوفر کیانی", "بابک صمدی", "سارا نعمت‌اللهی"],
        "کمدی",
        97,
        4.0,
    ),
    (
        "echo-of-the-hall",
        "پژواک تالار",
        "پیانیست جوان در تالاری متروکه صدایی می‌شنود که از اجرای سال‌ها پیش او می‌آید.",
        "مریم آذر",
        ["سامان راد", "شیوا امینی"],
        "درام",
        126,
        4.5,
    ),
    (
        "the-last-projection",
        "آخرین نمایش",
        "پیرمردی که تنها سالن سینمای شهر را می‌گرداند، برای بزرگ‌ترین نمایش عمرش آماده می‌شود.",
        "بهرام نیک‌پور",
        ["کیان مرادی", "مهسا رستمی", "بابک صمدی"],
        "درام",
        109,
        4.7,
    ),
]


def _local_to_utc_iso(day: date, hour: int) -> str:
    # Constructed as Tehran local wall time, then stored as UTC.
    local_wall = datetime(day.year, day.month, day.day, hour, 0, 0, tzinfo=timezone(TEHRAN_OFFSET))
    return local_wall.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seed(settings: Settings, today: date | None = None) -> None:
    """Deterministic and idempotent: re-running never duplicates rows."""
    today = today or datetime.now(timezone(TEHRAN_OFFSET)).date()
    db.init_db(settings)
    with db.write_tx(settings) as conn:
        for row_no in range(1, ROWS + 1):
            tier = "vip" if row_no >= 7 else "standard"
            price = VIP_PRICE if tier == "vip" else STANDARD_PRICE
            for seat_no in range(1, SEATS_PER_ROW + 1):
                conn.execute(
                    "INSERT OR IGNORE INTO seats (id, row_no, seat_no, tier, price) VALUES (?, ?, ?, ?, ?)",
                    (f"R{row_no}-S{seat_no}", row_no, seat_no, tier, price),
                )

        for slug, title, synopsis, director, cast, genre, duration, rating in MOVIES:
            conn.execute(
                "INSERT OR IGNORE INTO movies (slug, title, synopsis, director, cast_json, genre, duration_minutes, rating, poster_url) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (slug, title, synopsis, director, json.dumps(cast, ensure_ascii=False), genre, duration, rating, f"/posters/{slug}.svg"),
            )
            movie_id = conn.execute("SELECT id FROM movies WHERE slug = ?", (slug,)).fetchone()["id"]
            for offset in range(SHOWTIME_DAYS):
                day = today + timedelta(days=offset)
                for hour in SHOWTIME_HOURS_LOCAL:
                    conn.execute(
                        "INSERT OR IGNORE INTO showtimes (movie_id, hall, starts_at) VALUES (?, ?, ?)",
                        (movie_id, HALL, _local_to_utc_iso(day, hour)),
                    )


def seed_if_empty(settings: Settings) -> None:
    """Startup convenience: seed catalog only if no movies exist yet."""
    with db.read_conn(settings) as conn:
        has_movies = conn.execute("SELECT 1 FROM movies LIMIT 1").fetchone() is not None
    if not has_movies:
        seed(settings)


def main() -> None:
    settings = Settings.from_env()
    seed(settings)
    print("seeded:", settings.db_path)


if __name__ == "__main__":
    main()
