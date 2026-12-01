import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

import billing
import worker

DB_PATH = os.environ.get("ORCHESTRATOR_DB", "/tmp/orchestrator.db")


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
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            amount_cents INTEGER NOT NULL,
            preset TEXT NOT NULL,
            state TEXT NOT NULL,
            deadline INTEGER NOT NULL,
            refund_count INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()
    billing.init()
    worker.init()


def _order(conn, order_id):
    return conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()


def submit(order_id, amount_cents, preset, now):
    conn = connect()
    if _order(conn, order_id) is not None:
        conn.close()
        return {"ok": False, "duplicate": True}
    charge_key = f"charge:{order_id}"
    charge = billing.charge(order_id, amount_cents, charge_key, now)
    if not charge["ok"]:
        conn.close()
        return {"ok": False, "error": "charge_rejected"}
    token = f"{order_id}:token"
    reserve = worker.reserve(order_id, token, 1, now)
    if not reserve["ok"]:
        conn.close()
        return {"ok": False, "error": "reserve_rejected"}
    conn.execute(
        "INSERT INTO orders(order_id, amount_cents, preset, state, deadline, refund_count, created_at) VALUES(?,?,?,'reserved',?,0,?)",
        (order_id, amount_cents, preset, now, now),
    )
    conn.commit()
    row = _order(conn, order_id)
    conn.close()
    return {"ok": True, "order_id": order_id, "state": row["state"]}


def begin(order_id, now):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    if row["state"] != "reserved":
        conn.close()
        return {"ok": False, "error": "not_reserved", "state": row["state"]}
    result = worker.run(order_id, row["preset"], now)
    if not result["ok"]:
        conn.close()
        return {"ok": False, "error": "encode_rejected"}
    deadline = now + 5
    conn.execute("UPDATE orders SET state='encoding', deadline=? WHERE order_id=?", (deadline, order_id))
    conn.commit()
    conn.close()
    return {"ok": True, "order_id": order_id, "state": "encoding", "deadline": deadline}


def expire(order_id, now):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    if row["state"] != "encoding":
        conn.close()
        return {"ok": False, "error": "not_encoding", "state": row["state"]}
    if now < row["deadline"]:
        conn.close()
        return {"ok": False, "error": "not_expired", "deadline": row["deadline"]}
    refund_amount = row["amount_cents"] // 3
    refund_key = f"refund:{order_id}"
    refund = billing.refund(order_id, refund_amount, refund_key, now)
    release_key = f"release:{order_id}"
    release = worker.release(order_id, release_key, now)
    conn.execute("UPDATE orders SET state='compensated' WHERE order_id=?", (order_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "order_id": order_id, "state": "compensated", "refund": refund, "release": release}


def replay(order_id, now):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    if row["state"] != "compensated":
        conn.close()
        return {"ok": False, "error": "not_compensated", "state": row["state"]}
    refund_amount = row["amount_cents"] // 3
    refund_key = f"refund:{order_id}"
    refund = billing.refund(order_id, refund_amount, refund_key, now)
    release_key = f"release:{order_id}"
    release = worker.release(order_id, release_key, now)
    conn.close()
    return {"ok": True, "order_id": order_id, "state": "compensated", "refund": refund, "release": release}


def credit(order_id, amount_cents, now):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    refund_key = f"refund:{order_id}"
    result = billing.refund(order_id, amount_cents, refund_key, now)
    if result["ok"]:
        conn.execute("UPDATE orders SET refund_count=refund_count + 1 WHERE order_id=?", (order_id,))
    conn.commit()
    conn.close()
    return result


def show(order_id):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
    result = dict(row)
    conn.close()
    result["billing"] = billing.balance(order_id)
    result["worker"] = worker.status(order_id)
    return {"ok": True, **result}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Video order saga")
    parser.add_argument("command", choices=["init", "submit", "begin", "expire", "replay", "credit", "show"])
    parser.add_argument("--order")
    parser.add_argument("--amount", type=int)
    parser.add_argument("--preset", default="720p")
    parser.add_argument("--now", type=int, default=0)
    args = parser.parse_args(argv)

    if args.command == "init":
        init()
        print(json.dumps({"ok": True}))
    elif args.command == "submit":
        if not args.order or args.amount is None:
            parser.error("submit requires --order and --amount")
        print(json.dumps(submit(args.order, args.amount, args.preset, args.now)))
    elif args.command == "begin":
        if not args.order:
            parser.error("begin requires --order")
        print(json.dumps(begin(args.order, args.now)))
    elif args.command == "expire":
        if not args.order:
            parser.error("expire requires --order")
        print(json.dumps(expire(args.order, args.now)))
    elif args.command == "replay":
        if not args.order:
            parser.error("replay requires --order")
        print(json.dumps(replay(args.order, args.now)))
    elif args.command == "credit":
        if not args.order or args.amount is None:
            parser.error("credit requires --order and --amount")
        print(json.dumps(credit(args.order, args.amount, args.now)))
    elif args.command == "show":
        if not args.order:
            parser.error("show requires --order")
        print(json.dumps(show(args.order)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
