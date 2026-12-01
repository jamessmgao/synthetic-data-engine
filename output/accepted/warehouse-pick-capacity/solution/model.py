"""SQLite schema and connection helpers for the warehouse picking service."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = "/tmp/warehouse.db"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect(db_path: str = DEFAULT_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection, immediate: bool = False):
    conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
    try:
        yield conn
    except Exception:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


_SCHEMA = [
    """
CREATE TABLE IF NOT EXISTS inventory (
    sku TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
)
""",
    """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL CHECK (status IN ('open', 'picked', 'cancelled'))
)
""",
    """
CREATE TABLE IF NOT EXISTS pick_staging (
    pick_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    dock TEXT NOT NULL,
    hour INTEGER NOT NULL CHECK (hour >= 0 AND hour < 24),
    status TEXT NOT NULL CHECK (status IN ('prepared', 'committed', 'cancelled')),
    held_by TEXT,
    created_at TEXT NOT NULL
)
""",
    """
CREATE TABLE IF NOT EXISTS pick_bookings (
    booking_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    dock TEXT NOT NULL,
    hour INTEGER NOT NULL CHECK (hour >= 0 AND hour < 24),
    held_by TEXT,
    created_at TEXT NOT NULL
)
""",
    "CREATE INDEX IF NOT EXISTS idx_pick_bookings_dock_hour ON pick_bookings(dock, hour)",
    """
CREATE TRIGGER IF NOT EXISTS pick_staging_capacity_before_insert
BEFORE INSERT ON pick_staging
WHEN NEW.status = 'prepared' AND (
  SELECT COUNT(*) FROM pick_staging
  WHERE dock = NEW.dock AND hour = NEW.hour AND status = 'prepared'
) >= 3
BEGIN
  SELECT RAISE(ABORT, 'dock hour is full');
END
""",
    "CREATE INDEX IF NOT EXISTS idx_pick_staging_status ON pick_staging(status)",
]


def init_db(db_path: str = DEFAULT_DB) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            for stmt in _SCHEMA:
                conn.execute(stmt)
            for sku in ("A", "B", "C"):
                conn.execute(
                    "INSERT OR IGNORE INTO inventory(sku, quantity) VALUES (?, ?)",
                    (sku, 100),
                )
    finally:
        conn.close()


def reset_db(db_path: str = DEFAULT_DB) -> None:
    for suffix in ("", "-wal", "-shm"):
        Path(db_path + suffix).unlink(missing_ok=True)
    init_db(db_path)
