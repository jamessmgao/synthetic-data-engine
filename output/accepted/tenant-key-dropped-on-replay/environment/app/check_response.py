import sys
from cluster import Cluster


def check():
    cluster = Cluster(["A", "B", "C"])
    cluster.book("alpha", "req1", "room1", 1)
    cluster.book("beta", "req1", "room2", 2)
    cluster.failover("B")
    cluster.recover_node("A")
    cluster.failover("A")
    resp = cluster.book("alpha", "req1", "room1", 1)
    if resp["tenant_id"] != "alpha" or resp["booking_id"] != "alpha:req1":
        print(f"CHECK_FAILED: tenant={resp['tenant_id']} booking_id={resp['booking_id']}")
        return 1
    print("RESPONSE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(check())
