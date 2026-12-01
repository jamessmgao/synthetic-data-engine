from __future__ import annotations

import json
import sys

from cluster import Cluster


def run_simulation(commands: list[dict]) -> dict:
    cluster = Cluster(["A", "B", "C"])
    results = []
    for cmd in commands:
        kind = cmd["kind"]
        if kind == "book":
            resp = cluster.book(cmd["tenant_id"], cmd["request_id"], cmd["resource"], cmd["quantity"])
            results.append({"cmd": cmd, "response": resp})
        elif kind == "failover":
            cluster.failover(cmd["new_leader"])
            results.append({"cmd": cmd, "leader": cluster.leader_id})
        elif kind == "recover":
            cluster.recover_node(cmd["node_id"], cmd.get("from_log"))
            results.append({"cmd": cmd, "node_state": cluster.nodes[cmd["node_id"]].state()})
        elif kind == "check_invariant":
            ok, msg = cluster.check_invariant()
            results.append({"cmd": cmd, "ok": ok, "msg": msg})
        elif kind == "check_idempotency":
            ok, msg = cluster.check_idempotency(cmd["tenant_id"], cmd["request_id"])
            results.append({"cmd": cmd, "ok": ok, "msg": msg})
        elif kind == "state":
            nid = cmd.get("node_id")
            if nid:
                results.append({"cmd": cmd, "state": cluster.nodes[nid].state()})
            else:
                results.append({"cmd": cmd, "state": cluster.state()})
    return {"results": results}


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--commands":
        raw = sys.stdin.read()
        commands = json.loads(raw)
        result = run_simulation(commands)
        print(json.dumps(result, indent=2))
    else:
        print("Usage: main.py --commands < commands.json")
        sys.exit(1)


if __name__ == "__main__":
    main()
