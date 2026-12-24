from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from .config import Settings

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
PURGE_LOCKS_SQL = "DELETE FROM seat_locks WHERE expires_at <= ?"
PURGE_HOLDS_SQL = "UPDATE holds SET status = 'expired' WHERE status = 'active' AND expires_at <= ?"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def add_seconds(ts: str, seconds: int) -> str:
    dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(settings: Settings) -> sqlite3.Connection:
    # One connection per call; sync routes run in the threadpool so each request opens its own.
    conn = sqlite3.connect(settings.db_path, timeout=10.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


def init_db(settings: Settings) -> None:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(settings)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    finally:
        conn.close()


def purge(conn: sqlite3.Connection, now: str) -> None:
    # Lock rows exist only for active holds, so drop any lock whose TTL has passed.
    conn.execute(PURGE_LOCKS_SQL, (now,))
    conn.execute(PURGE_HOLDS_SQL, (now,))


@contextmanager
def read_conn(settings: Settings) -> Iterator[sqlite3.Connection]:
    conn = connect(settings)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def write_tx(settings: Settings) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE transaction; rolls back on any exception, purges expired rows first."""
    conn = connect(settings)
    try:
        conn.execute("BEGIN IMMEDIATE")
        purge(conn, utc_now())
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def sweep(settings: Settings) -> None:
    """Housekeeping only: purge expired locks and mark stale holds expired."""
    try:
        with write_tx(settings) as conn:
            pass
    except sqlite3.Error:
        pass
