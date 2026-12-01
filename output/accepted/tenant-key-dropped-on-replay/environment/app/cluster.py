from __future__ import annotations

from booking import BookingNode, response_from_entry, MAX_CACHE_ENTRIES


def _log_key(entry: dict) -> str:
    return entry["request_id"]


class Cluster:
    def __init__(self, node_ids: list[str]) -> None:
        self.nodes: dict[str, BookingNode] = {
            nid: BookingNode(nid, [n for n in node_ids if n != nid])
            for nid in node_ids
        }
        self.leader_id: str | None = None
        self._elect_leader(node_ids[0])

    def _elect_leader(self, node_id: str) -> None:
        new_term = max(n.term for n in self.nodes.values()) + 1
        for node in self.nodes.values():
            node.become_follower(new_term)
        leader = self.nodes[node_id]
        leader.become_leader(new_term)
        self.leader_id = node_id

    def _leader(self) -> BookingNode:
        if self.leader_id is None or not self.nodes[self.leader_id].alive:
            raise RuntimeError("no live leader")
        return self.nodes[self.leader_id]

    def _majority(self) -> int:
        return len(self.nodes) // 2 + 1

    def book(self, tenant_id: str, request_id: str, resource: str, quantity: int) -> dict:
        leader = self._leader()
        cached, entry = leader.propose(tenant_id, request_id, resource, quantity)
        if cached is not None:
            return cached
        leader.append_entry(entry)
        leader.store(entry)
        acked = 1
        for nid, node in self.nodes.items():
            if nid == self.leader_id or not node.alive:
                continue
            if entry["index"] <= len(node.log) + 1:
                if len(node.log) < entry["index"]:
                    node.append_entry(entry)
                acked += 1
        if acked >= self._majority():
            leader.commit_to(entry["index"])
            for nid, node in self.nodes.items():
                if node.alive and entry["index"] <= len(node.log):
                    node.commit_to(entry["index"])
        return response_from_entry(entry)

    def failover(self, new_leader_id: str) -> None:
        old_leader = self.nodes[self.leader_id]
        old_leader.alive = False
        old_leader.become_follower()
        self._elect_leader(new_leader_id)

    def recover_node(self, node_id: str, from_log: list[dict] | None = None) -> None:
        node = self.nodes[node_id]
        if from_log is not None:
            node.restore(from_log)
        else:
            best_log = []
            for n in self.nodes.values():
                if n.alive and len(n.log) > len(best_log):
                    best_log = n.log
            node.restore(best_log)
        node.cache.rebuild({_log_key(entry): entry for entry in node.log})
        node.alive = True
        node.become_follower(self._leader().term)

    def occupancy_report(self) -> dict:
        leader = self._leader()
        return {
            tenant: dict(resources)
            for tenant, resources in sorted(leader.bookings.items())
        }

    def follower_read(self, node_id: str, tenant_id: str, request_id: str):
        node = self.nodes[node_id]
        if not node.alive:
            return None
        return node.cache.lookup(tenant_id, request_id)

    def replication_health(self) -> str:
        alive = sum(1 for n in self.nodes.values() if n.alive)
        total = len(self.nodes)
        if alive == total:
            return "healthy"
        return f"degraded ({alive}/{total} nodes)"

    def state(self) -> dict:
        return {
            "leader_id": self.leader_id,
            "replication_health": self.replication_health(),
            "nodes": {nid: node.state() for nid, node in sorted(self.nodes.items())},
        }

    def check_invariant(self) -> tuple[bool, str]:
        bookings_by_tenant: dict[str, dict[str, int]] = {}
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            for tenant, resources in node.bookings.items():
                if tenant not in bookings_by_tenant:
                    bookings_by_tenant[tenant] = {}
                for res, qty in resources.items():
                    prev = bookings_by_tenant[tenant].get(res, 0)
                    if prev != 0 and prev != qty:
                        return False, f"inconsistent {tenant}/{res}: {prev} vs {qty} on {nid}"
                    bookings_by_tenant[tenant][res] = qty
        for tenant, resources in bookings_by_tenant.items():
            for res, qty in resources.items():
                if qty < 0:
                    return False, f"negative booking {tenant}/{res}: {qty}"
        # invariant: 1
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            for entry in node.log:
                if entry.get("kind") == "book" and entry["status"] == "ok":
                    resp = node.cache.lookup(entry["tenant_id"], entry["request_id"])
                    if resp is not None and resp["tenant_id"] != entry["tenant_id"]:
                        return False, f"response mismatch on {nid}"
        # invariant: 2
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            seen: set = set()
            for entry in node.log:
                if entry.get("kind") == "book":
                    pair = (entry["tenant_id"], entry["request_id"])
                    if pair in seen:
                        return False, f"duplicate processing on {nid}"
                    seen.add(pair)
        # invariant: 3
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            if len(node.cache.entries) > MAX_CACHE_ENTRIES:
                return False, f"cache limit exceeded on {nid}"
        # invariant: 4
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            counts = {}
            for entry in node.log:
                if entry.get("kind") == "book":
                    counts[entry["request_id"]] = counts.get(entry["request_id"], 0) + 1
            for entry in node.log:
                if entry.get("kind") != "book" or counts[entry["request_id"]] != 1:
                    continue
                response = node.response_for_request(entry["request_id"])
                if response is None or response["tenant_id"] != entry["tenant_id"]:
                    return False, f"response unavailable on {nid}"
        # invariant: 5
        for nid, node in self.nodes.items():
            if not node.alive:
                continue
            for key, resp in node.cache.entries.items():
                if resp["index"] > node.commit_index:
                    return False, f"cache ahead of commit on {nid}"
        return True, "ok"

    def check_idempotency(self, tenant_id: str, request_id: str) -> tuple[bool, str]:
        leader = self._leader()
        cached = leader.cache.lookup(tenant_id, request_id)
        if cached is not None and cached["tenant_id"] != tenant_id:
            return False, f"idempotency check failed for {tenant_id}/{request_id}"
        return True, "ok"
