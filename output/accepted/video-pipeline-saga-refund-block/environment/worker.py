import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

DB_PATH = os.environ.get("WORKER_DB", "/tmp/worker.db")


def connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init(db_path=DB_PATH):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS reservations (
            order_id TEXT PRIMARY KEY,
            token TEXT NOT NULL,
            slots INTEGER NOT NULL,
            state TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS outputs (
            output_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL UNIQUE,
            preset TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            completed_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS released_slots (
            key TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            slots INTEGER NOT NULL,
            released_at INTEGER NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


def reserve(order_id, token, slots, now):
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO reservations(order_id, token, slots, state, created_at) VALUES(?,?,?,'reserved',?)",
            (order_id, token, slots, now),
        )
        conn.commit()
        result = {"ok": True, "order_id": order_id, "token": token}
    except sqlite3.IntegrityError:
        conn.rollback()
        row = conn.execute("SELECT token FROM reservations WHERE order_id=?", (order_id,)).fetchone()
        result = {
            "ok": False,
            "duplicate": True,
            "order_id": order_id,
            "token": row["token"] if row else None,
        }
    conn.close()
    return result


def run(order_id, preset, now):
    conn = connect()
    row = conn.execute("SELECT * FROM reservations WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    if row["state"] != "reserved":
        conn.close()
        return {"ok": False, "error": "not_reserved", "state": row["state"]}
    size = 1024 + len(order_id) * 17 + len(preset) * 31
    conn.execute(
        "INSERT INTO outputs(order_id, preset, size_bytes, completed_at) VALUES(?,?,?,?) "
        "ON CONFLICT(order_id) DO NOTHING",
        (order_id, preset, size, now),
    )
    conn.commit()
    output = conn.execute("SELECT * FROM outputs WHERE order_id=?", (order_id,)).fetchone()
    conn.close()
    return {
        "ok": True,
        "order_id": order_id,
        "preset": preset,
        "size_bytes": output["size_bytes"],
        "completed_at": output["completed_at"],
    }


def reservation(order_id):
    conn = connect()
    row = conn.execute(
        "SELECT order_id, token, slots, state, created_at FROM reservations WHERE order_id=?",
        (order_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return {"order_id": order_id, "state": "unknown", "token": None, "slots": 0}
    return dict(row)


def status(order_id):
    conn = connect()
    output = conn.execute("SELECT * FROM outputs WHERE order_id=?", (order_id,)).fetchone()
    if output is not None:
        conn.close()
        return {
            "order_id": order_id,
            "state": "completed",
            "preset": output["preset"],
            "size_bytes": output["size_bytes"],
            "completed_at": output["completed_at"],
        }
    row = conn.execute("SELECT state FROM reservations WHERE order_id=?", (order_id,)).fetchone()
    conn.close()
    state = row["state"] if row is not None else "unknown"
    return {"order_id": order_id, "state": state}


def release(order_id, key, now):
    conn = connect()
    row = conn.execute("SELECT slots FROM reservations WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    try:
        conn.execute(
            "INSERT INTO released_slots(key, order_id, slots, released_at) VALUES(?,?,?,?)",
            (key, order_id, row["slots"], now),
        )
        conn.execute("UPDATE reservations SET state='released' WHERE order_id=?", (order_id,))
        conn.commit()
        result = {"ok": True, "slots": row["slots"]}
    except sqlite3.IntegrityError:
        conn.rollback()
        result = {"ok": True, "duplicate": True, "slots": row["slots"]}
    conn.close()
    return result


def outputs():
    conn = connect()
    rows = conn.execute(
        "SELECT output_id, order_id, preset, size_bytes, completed_at FROM outputs ORDER BY output_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Transcoding worker")
    parser.add_argument("command", choices=["init", "reserve", "run", "reservation", "status", "release", "outputs"])
    parser.add_argument("--order")
    parser.add_argument("--token")
    parser.add_argument("--slots", type=int, default=1)
    parser.add_argument("--preset", default="720p")
    parser.add_argument("--key")
    parser.add_argument("--now", type=int, default=0)
    args = parser.parse_args(argv)

    if args.command == "init":
        init()
        print(json.dumps({"ok": True}))
    elif args.command == "reserve":
        if not args.order or not args.token:
            parser.error("reserve requires --order and --token")
        print(json.dumps(reserve(args.order, args.token, args.slots, args.now)))
    elif args.command == "run":
        if not args.order:
            parser.error("run requires --order")
        print(json.dumps(run(args.order, args.preset, args.now)))
    elif args.command == "reservation":
        if not args.order:
            parser.error("reservation requires --order")
        print(json.dumps(reservation(args.order)))
    elif args.command == "status":
        if not args.order:
            parser.error("status requires --order")
        print(json.dumps(status(args.order)))
    elif args.command == "release":
        if not args.order or not args.key:
            parser.error("release requires --order and --key")
        print(json.dumps(release(args.order, args.key, args.now)))
    elif args.command == "outputs":
        print(json.dumps(outputs()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
