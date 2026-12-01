"""Warehouse order and dock scheduling operations."""
from __future__ import annotations

import sqlite3
from typing import Iterable

from model import connect, now_iso, transaction

PICK_CAPACITY = 3


class CapacityError(RuntimeError):
    pass


class StateError(RuntimeError):
    pass


def active_slot_rows(conn: sqlite3.Connection, dock: str, hour: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT 'prepared' AS source, pick_id AS item_id, dock, hour
          FROM pick_staging
         WHERE dock = ? AND hour = ? AND status = 'prepared'
        UNION ALL
        SELECT 'booked' AS source, booking_id AS item_id, dock, hour
          FROM pick_bookings
         WHERE dock = ? AND hour = ?
        """,
        (dock, hour, dock, hour),
    ).fetchall()


def inspect_slot(db_path: str, dock: str, hour: int, holder: str) -> list[sqlite3.Row]:
    conn = connect(db_path)
    try:
        with transaction(conn):
            rows = active_slot_rows(conn, dock, hour)
            conn.execute(
                """
                UPDATE pick_staging
                   SET held_by = ?
                 WHERE dock = ? AND hour = ? AND status = 'prepared'
                """,
                (holder, dock, hour),
            )
            conn.execute(
                """
                UPDATE pick_bookings
                   SET held_by = ?
                 WHERE dock = ? AND hour = ?
                """,
                (holder, dock, hour),
            )
        return rows
    finally:
        conn.close()


def reserve_pick(
    db_path: str,
    order_id: str,
    dock: str,
    hour: int,
    pick_id: str,
    holder: str,
) -> None:
    if not 0 <= hour < 24:
        raise ValueError("hour must be between 0 and 23")
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            rows = active_slot_rows(conn, dock, hour)
            if len(rows) >= PICK_CAPACITY:
                raise CapacityError("dock hour is full")
            conn.execute(
                """
                INSERT INTO pick_staging(
                    pick_id, order_id, dock, hour, status, held_by, created_at
                )
                VALUES (?, ?, ?, ?, 'prepared', ?, ?)
                """,
                (pick_id, order_id, dock, hour, holder, now_iso()),
            )
    finally:
        conn.close()


def create_order(
    db_path: str,
    order_id: str,
    sku: str,
    quantity: int,
) -> None:
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            row = conn.execute(
                "SELECT quantity FROM inventory WHERE sku = ?", (sku,)
            ).fetchone()
            if row is None:
                raise StateError("unknown sku")
            if row["quantity"] < quantity:
                raise CapacityError("insufficient inventory")
            conn.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE sku = ?",
                (quantity, sku),
            )
            conn.execute(
                """
                INSERT INTO orders(order_id, sku, quantity, status)
                VALUES (?, ?, ?, 'open')
                """,
                (order_id, sku, quantity),
            )
    finally:
        conn.close()


def stage_pick(
    db_path: str,
    order_id: str,
    dock: str,
    hour: int,
    pick_id: str,
    holder: str,
) -> None:
    reserve_pick(db_path, order_id, dock, hour, pick_id, holder)


def record_pick(
    db_path: str,
    order_id: str,
    dock: str,
    hour: int,
    pick_id: str,
) -> None:
    if not 0 <= hour < 24:
        raise ValueError("hour must be between 0 and 23")
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            rows = active_slot_rows(conn, dock, hour)
            if len(rows) >= PICK_CAPACITY:
                raise CapacityError("dock hour is full")
            conn.execute(
                """
                INSERT INTO pick_staging(
                    pick_id, order_id, dock, hour, status, held_by, created_at
                )
                VALUES (?, ?, ?, ?, 'prepared', NULL, ?)
                """,
                (pick_id, order_id, dock, hour, now_iso()),
            )
    finally:
        conn.close()


def plan_wave(db_path: str, requests: list[dict[str, object]]) -> dict[str, list[str]]:
    accepted: list[str] = []
    rejected: list[str] = []

    for request in requests:
        create_order(
            db_path,
            str(request["order_id"]),
            str(request["sku"]),
            int(request["quantity"]),
        )
        try:
            reserve_pick(
                db_path,
                str(request["order_id"]),
                str(request["dock"]),
                int(request["hour"]),
                str(request["pick_id"]),
                str(request["holder"]),
            )
        except CapacityError:
            rejected.append(str(request["pick_id"]))
        else:
            accepted.append(str(request["pick_id"]))

    return {"accepted": accepted, "rejected": rejected}


def commit_pick(db_path: str, pick_id: str, booking_id: str) -> None:
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            staged = conn.execute(
                "SELECT * FROM pick_staging WHERE pick_id = ?", (pick_id,)
            ).fetchone()
            if staged is None:
                raise StateError("unknown pick")
            if staged["status"] != "prepared":
                raise StateError("pick is not prepared")

            conn.execute(
                """
                INSERT INTO pick_bookings(
                    booking_id, order_id, dock, hour, created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    booking_id,
                    staged["order_id"],
                    staged["dock"],
                    staged["hour"],
                    now_iso(),
                ),
            )
            conn.execute(
                "UPDATE pick_staging SET status = 'committed' WHERE pick_id = ?",
                (pick_id,),
            )
            conn.execute(
                "UPDATE orders SET status = 'picked' WHERE order_id = ?",
                (staged["order_id"],),
            )
    finally:
        conn.close()


def cancel_pick(db_path: str, pick_id: str) -> None:
    conn = connect(db_path)
    try:
        with transaction(conn, immediate=True):
            staged = conn.execute(
                "SELECT * FROM pick_staging WHERE pick_id = ?", (pick_id,)
            ).fetchone()
            if staged is None:
                raise StateError("unknown pick")
            if staged["status"] != "prepared":
                raise StateError("pick is not prepared")
            conn.execute(
                "UPDATE pick_staging SET status = 'cancelled' WHERE pick_id = ?",
                (pick_id,),
            )
            conn.execute(
                "UPDATE orders SET status = 'cancelled' WHERE order_id = ?",
                (staged["order_id"],),
            )
    finally:
        conn.close()


def capacity_violations(db_path: str) -> list[dict[str, object]]:
    conn = connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT dock, hour, COUNT(*) AS total
              FROM (
                SELECT dock, hour FROM pick_staging
                 WHERE status = 'prepared'
                UNION ALL
                SELECT dock, hour FROM pick_bookings
              )
             GROUP BY dock, hour
             HAVING COUNT(*) > ?
            """,
            (PICK_CAPACITY,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def picks(db_path: str, pick_ids: Iterable[str]) -> list[dict[str, object]]:
    values = list(pick_ids)
    if not values:
        return []
    placeholders = ",".join("?" for _ in values)
    conn = connect(db_path)
    try:
        rows = conn.execute(
            f"SELECT * FROM pick_staging WHERE pick_id IN ({placeholders})",
            values,
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
