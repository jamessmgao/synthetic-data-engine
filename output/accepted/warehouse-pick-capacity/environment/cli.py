"""Command line interface for warehouse inventory and pick scheduling."""
from __future__ import annotations

import argparse
import json
import sys

from model import DEFAULT_DB, init_db, reset_db
from service import (
    cancel_pick,
    capacity_violations,
    commit_pick,
    create_order,
    picks,
    plan_wave,
    stage_pick,
)


def add_db(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", default=DEFAULT_DB)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="warehouse")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    add_db(p)

    p = sub.add_parser("reset")
    add_db(p)

    p = sub.add_parser("create-order")
    add_db(p)
    p.add_argument("--order-id", required=True)
    p.add_argument("--sku", required=True)
    p.add_argument("--quantity", type=int, required=True)

    p = sub.add_parser("stage-pick")
    add_db(p)
    p.add_argument("--order-id", required=True)
    p.add_argument("--dock", required=True)
    p.add_argument("--hour", type=int, required=True)
    p.add_argument("--pick-id", required=True)
    p.add_argument("--holder", required=True)

    p = sub.add_parser("plan-wave")
    add_db(p)
    p.add_argument("--request", action="append", required=True)

    p = sub.add_parser("commit-pick")
    add_db(p)
    p.add_argument("--pick-id", required=True)
    p.add_argument("--booking-id", required=True)

    p = sub.add_parser("cancel-pick")
    add_db(p)
    p.add_argument("--pick-id", required=True)

    p = sub.add_parser("violations")
    add_db(p)

    p = sub.add_parser("picks")
    add_db(p)
    p.add_argument("--pick-id", action="append", default=[])

    args = parser.parse_args(argv)
    db = args.db

    try:
        if args.cmd == "init":
            init_db(db)
            print("ok")
        elif args.cmd == "reset":
            reset_db(db)
            print("ok")
        elif args.cmd == "create-order":
            create_order(db, args.order_id, args.sku, args.quantity)
            print("ok")
        elif args.cmd == "stage-pick":
            stage_pick(db, args.order_id, args.dock, args.hour, args.pick_id, args.holder)
            print("ok")
        elif args.cmd == "plan-wave":
            requests = []
            for raw in args.request:
                fields = raw.split(":")
                if len(fields) != 7:
                    raise ValueError("request must have seven colon-separated fields")
                requests.append(
                    {
                        "order_id": fields[0],
                        "sku": fields[1],
                        "quantity": int(fields[2]),
                        "dock": fields[3],
                        "hour": int(fields[4]),
                        "pick_id": fields[5],
                        "holder": fields[6],
                    }
                )
            result = plan_wave(db, requests)
            print(json.dumps(result, sort_keys=True))
        elif args.cmd == "commit-pick":
            commit_pick(db, args.pick_id, args.booking_id)
            print("ok")
        elif args.cmd == "cancel-pick":
            cancel_pick(db, args.pick_id)
            print("ok")
        elif args.cmd == "violations":
            found = capacity_violations(db)
            print(json.dumps(found, sort_keys=True))
            return 1 if found else 0
        elif args.cmd == "picks":
            print(json.dumps(picks(db, args.pick_id), sort_keys=True))
        else:
            parser.error("unknown command")
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
