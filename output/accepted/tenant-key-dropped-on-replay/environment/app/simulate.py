import sys
from cluster import Cluster


def run_scenario():
    cluster = Cluster(["A", "B", "C"])
    cluster.book("alpha", "req1", "room1", 1)
    cluster.book("beta", "req2", "room2", 1)

    leader = cluster._leader()
    _, entry = leader.propose("alpha", "req3", "room3", 1)
    leader.append_entry(entry)
    for nid, node in cluster.nodes.items():
        if nid != cluster.leader_id and node.alive:
            node.append_entry(entry)

    cluster.failover("B")
    cluster.recover_node("A")

    cluster.book("alpha", "req3", "room3", 1)

    ok, msg = cluster.check_invariant()
    if not ok:
        print("state check failed")
        return 1

    report = cluster.occupancy_report()
    if report.get("alpha", {}).get("room3", 0) != 1:
        print(f"occupancy report: alpha/room3={report.get('alpha', {}).get('room3', 0)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run_scenario())
