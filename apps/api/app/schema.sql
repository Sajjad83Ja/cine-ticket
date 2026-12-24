-- CineTicket schema (architecture §4). All timestamps are UTC strings YYYY-MM-DDTHH:MM:SSZ.

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    synopsis TEXT NOT NULL,
    director TEXT NOT NULL,
    cast_json TEXT NOT NULL,
    genre TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    rating REAL NOT NULL,
    poster_url TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS showtimes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    movie_id INTEGER NOT NULL REFERENCES movies(id),
    hall TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    UNIQUE (movie_id, starts_at)
);
CREATE INDEX IF NOT EXISTS idx_showtimes_movie_starts ON showtimes(movie_id, starts_at);

CREATE TABLE IF NOT EXISTS seats (
    id TEXT PRIMARY KEY,
    row_no INTEGER NOT NULL,
    seat_no INTEGER NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('standard', 'vip')),
    price INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS holds (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    showtime_id INTEGER NOT NULL REFERENCES showtimes(id),
    status TEXT NOT NULL CHECK (status IN ('active', 'paid', 'released', 'expired', 'failed')),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    total INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_holds_status_expires ON holds(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_holds_user ON holds(user_id);

CREATE TABLE IF NOT EXISTS hold_seats (
    hold_id TEXT NOT NULL REFERENCES holds(id) ON DELETE CASCADE,
    seat_id TEXT NOT NULL REFERENCES seats(id),
    PRIMARY KEY (hold_id, seat_id)
);

-- One active hold per (showtime, seat); rows are deleted on release/expiry/failure.
CREATE TABLE IF NOT EXISTS seat_locks (
    showtime_id INTEGER NOT NULL REFERENCES showtimes(id),
    seat_id TEXT NOT NULL REFERENCES seats(id),
    hold_id TEXT NOT NULL REFERENCES holds(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL,
    PRIMARY KEY (showtime_id, seat_id)
);
CREATE INDEX IF NOT EXISTS idx_seat_locks_expires ON seat_locks(expires_at);
CREATE INDEX IF NOT EXISTS idx_seat_locks_hold ON seat_locks(hold_id);

CREATE TABLE IF NOT EXISTS bookings (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    showtime_id INTEGER NOT NULL REFERENCES showtimes(id),
    hold_id TEXT NOT NULL UNIQUE REFERENCES holds(id),
    total INTEGER NOT NULL,
    ticket_code TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookings_user_created ON bookings(user_id, created_at DESC);

-- One confirmed booking per (showtime, seat): the hard double-booking guard (R5, AC-43).
CREATE TABLE IF NOT EXISTS booking_seats (
    showtime_id INTEGER NOT NULL REFERENCES showtimes(id),
    seat_id TEXT NOT NULL REFERENCES seats(id),
    booking_id TEXT NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    PRIMARY KEY (showtime_id, seat_id)
);
CREATE INDEX IF NOT EXISTS idx_booking_seats_booking ON booking_seats(booking_id);
