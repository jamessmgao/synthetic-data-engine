"""Data models for the URL shortener with click analytics."""

import sqlite3
import os

DB_PATH = os.environ.get("SHORTENER_DB", "/app/data/shortener.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    max_units INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS click_schedule (
    campaign_id INTEGER NOT NULL,
    units INTEGER NOT NULL,
    clicks INTEGER NOT NULL,
    PRIMARY KEY (campaign_id, units)
);
CREATE TABLE IF NOT EXISTS short_urls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    target_url TEXT NOT NULL,
    campaign_id INTEGER
);
CREATE TABLE IF NOT EXISTS clicks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    short_code TEXT NOT NULL,
    ts TEXT DEFAULT (datetime('now'))
);
"""


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    conn.executescript(_SCHEMA)
    conn.commit()
    conn.close()


def create_campaign(name, max_units, click_sched, code=None):
    conn = get_db()
    if code is None:
        n = 1
        while True:
            c = f"camp_{n:03d}"
            if not conn.execute("SELECT 1 FROM campaigns WHERE code=?", (c,)).fetchone():
                code = c
                break
            n += 1
    try:
        conn.execute(
            "INSERT INTO campaigns (code,name,max_units) VALUES (?,?,?)",
            (code, name, max_units),
        )
        cid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for units, clicks in click_sched:
            conn.execute(
                "INSERT INTO click_schedule (campaign_id,units,clicks) VALUES (?,?,?)",
                (cid, units, clicks),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        raise
    conn.close()
    return code


def get_all_campaigns():
    conn = get_db()
    rows = conn.execute(
        "SELECT id,code,name,max_units FROM campaigns ORDER BY id"
    ).fetchall()
    result = []
    for r in rows:
        sched = conn.execute(
            "SELECT units,clicks FROM click_schedule WHERE campaign_id=? ORDER BY units",
            (r["id"],),
        ).fetchall()
        result.append({
            "id": r["id"],
            "code": r["code"],
            "name": r["name"],
            "max_units": r["max_units"],
            "click_schedule": [(s["units"], s["clicks"]) for s in sched],
        })
    conn.close()
    return result


def clear_all():
    conn = get_db()
    conn.executescript(
        "DELETE FROM clicks; DELETE FROM short_urls; "
        "DELETE FROM click_schedule; DELETE FROM campaigns;"
    )
    conn.commit()
    conn.close()


def create_short_url(code, target, campaign_code=None):
    conn = get_db()
    cid = None
    if campaign_code:
        row = conn.execute("SELECT id FROM campaigns WHERE code=?", (campaign_code,)).fetchone()
        if row:
            cid = row["id"]
    conn.execute(
        "INSERT INTO short_urls (code,target_url,campaign_id) VALUES (?,?,?)",
        (code, target, cid),
    )
    conn.commit()
    conn.close()


def record_click(short_code):
    conn = get_db()
    conn.execute("INSERT INTO clicks (short_code) VALUES (?)", (short_code,))
    conn.commit()
    conn.close()


def get_clicks(short_code):
    conn = get_db()
    count = conn.execute(
        "SELECT COUNT(*) FROM clicks WHERE short_code=?", (short_code,)
    ).fetchone()[0]
    conn.close()
    return count
