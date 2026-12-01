import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

DB_PATH = os.environ.get("BILLING_DB", "/tmp/billing.db")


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
        CREATE TABLE IF NOT EXISTS ledger (
            entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL,
            op TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            key TEXT NOT NULL UNIQUE,
            occurred_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS ledger_order ON ledger(order_id);
        CREATE TABLE IF NOT EXISTS balances (
            order_id TEXT PRIMARY KEY,
            charged_cents INTEGER NOT NULL DEFAULT 0,
            refunded_cents INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    conn.commit()
    conn.close()


def record(conn, order_id, op, amount_cents, key, now):
    try:
        conn.execute(
            "INSERT INTO ledger(order_id, op, amount_cents, key, occurred_at) VALUES(?,?,?,?,?)",
            (order_id, op, amount_cents, key, now),
        )
        if op == "charge":
            conn.execute(
                "INSERT INTO balances(order_id, charged_cents, refunded_cents) VALUES(?, ?, 0) "
                "ON CONFLICT(order_id) DO UPDATE SET charged_cents=charged_cents + ?",
                (order_id, amount_cents, amount_cents),
            )
        elif op == "refund":
            conn.execute(
                "INSERT INTO balances(order_id, charged_cents, refunded_cents) VALUES(?, 0, ?) "
                "ON CONFLICT(order_id) DO UPDATE SET refunded_cents=refunded_cents + ?",
                (order_id, amount_cents, amount_cents),
            )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        conn.rollback()
        return False


def charge(order_id, amount_cents, key, now):
    conn = connect()
    ok = record(conn, order_id, "charge", amount_cents, key, now)
    conn.close()
    return {"ok": ok, "duplicate": not ok}


def refund(order_id, amount_cents, key, now):
    conn = connect()
    ok = record(conn, order_id, "refund", amount_cents, key, now)
    conn.close()
    return {"ok": ok, "duplicate": not ok}


def balance(order_id):
    conn = connect()
    row = conn.execute(
        "SELECT order_id, charged_cents, refunded_cents FROM balances WHERE order_id=?",
        (order_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return {"order_id": order_id, "charged_cents": 0, "refunded_cents": 0}
    return dict(row)


def ledger(order_id=None):
    conn = connect()
    if order_id:
        rows = conn.execute(
            "SELECT entry_id, order_id, op, amount_cents, key, occurred_at FROM ledger WHERE order_id=? ORDER BY entry_id",
            (order_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT entry_id, order_id, op, amount_cents, key, occurred_at FROM ledger ORDER BY entry_id"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Billing ledger for video orders")
    parser.add_argument("command", choices=["init", "charge", "refund", "balance", "ledger"])
    parser.add_argument("--order")
    parser.add_argument("--amount", type=int)
    parser.add_argument("--key")
    parser.add_argument("--now", type=int, default=0)
    args = parser.parse_args(argv)

    if args.command == "init":
        init()
        print(json.dumps({"ok": True}))
        return 0

    if args.command == "charge":
        if not args.order or args.amount is None or not args.key:
            parser.error("charge requires --order, --amount, --key")
        print(json.dumps(charge(args.order, args.amount, args.key, args.now)))
        return 0

    if args.command == "refund":
        if not args.order or args.amount is None or not args.key:
            parser.error("refund requires --order, --amount, --key")
        print(json.dumps(refund(args.order, args.amount, args.key, args.now)))
        return 0

    if args.command == "balance":
        if not args.order:
            parser.error("balance requires --order")
        print(json.dumps(balance(args.order)))
        return 0

    if args.command == "ledger":
        print(json.dumps(ledger(args.order)))
        return 0


if __name__ == "__main__":
    sys.exit(main())
