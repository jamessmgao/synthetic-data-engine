#!/usr/bin/env python3
import argparse
import json
import random
import sys

sys.path.insert(0, "/app")
from dispatch import DispatchCluster
from scenario import build_world, check_invariants
from sde_sched import Scheduler

def cluster_state(cluster):
    nodes = []
    for name in sorted(cluster.nodes):
        node = cluster.nodes[name]
        store = node.store
        nodes.append({
            "name": name,
            "down": node.down,
            "role": node.role,
            "commit_index": store.commit_index,
            "last_applied": store.last_applied,
            "wal_count": len(store.wal),
            "rides": [dict(r) for r in store.rides],
            "dedup": sorted(store.dedup),
            "dispatch_counts": store.get_dispatch_counts(),
            "snapshot": store.snapshot,
        })
    return {
        "nodes": nodes,
        "submitted": list(getattr(cluster, "_submitted", [])),
        "violations": [],
    }

def run_sequence(seq):
    scheduler = Scheduler(replay=seq)
    cluster = build_world(scheduler)
    scheduler.run()
    state = cluster_state(cluster)
    violation = check_invariants(cluster)
    if violation:
        state["violations"].append(violation)
    return state

def run_random(seeds, require_all_submitted):
    out = None
    for seed in seeds:
        s0 = Scheduler(seed=seed)
        build_world(s0)
        s0.run()
        schedule = s0.schedule
        violation = None
        last_state = None
        for i in range(1, len(schedule) + 1):
            prefix = schedule[:i]
            sched = Scheduler(replay=prefix)
            cluster = build_world(sched)
            sched.run()
            submitted = list(getattr(cluster, "_submitted", []))
            if require_all_submitted and len(submitted) < 2:
                continue
            v = check_invariants(cluster)
            last_state = cluster_state(cluster)
            if v:
                last_state["violations"].append(v)
                violation = last_state
                break
        if violation is None and last_state is None:
            sched = Scheduler(replay=schedule)
            cluster = build_world(sched)
            sched.run()
            last_state = cluster_state(cluster)
        if violation is None:
            out = last_state if out is None or not out["violations"] else out
        else:
            out = violation
            break
    if out is None:
        out = run_sequence(["client","dispatch"])
    return out

def main(argv=None):
    p = argparse.ArgumentParser(description="ride dispatch test driver")
    sub = p.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("random")
    rp.add_argument("--seeds", type=int, nargs="+", default=list(range(10)))
    rp.add_argument("--require-all-submitted", action="store_true")
    sp = sub.add_parser("sequence")
    sp.add_argument("--sequence", required=True)
    args = p.parse_args(argv)
    if args.cmd == "random":
        print(json.dumps(run_random(args.seeds, args.require_all_submitted), sort_keys=True))
    else:
        seq = json.loads(args.sequence)
        print(json.dumps(run_sequence(seq), sort_keys=True))

if __name__ == "__main__":
    main()
