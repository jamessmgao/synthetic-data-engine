from __future__ import annotations

from collections import defaultdict

MAX_CACHE_ENTRIES = 3


def response_from_entry(entry: dict) -> dict:
    return {
        "tenant_id": entry["tenant_id"],
        "request_id": entry["request_id"],
        "resource": entry["resource"],
        "quantity": entry["quantity"],
        "booking_id": entry["booking_id"],
        "status": entry["status"],
        "index": entry["index"],
        "term": entry["term"],
    }


class ResponseCache:
    def __init__(self) -> None:
        self.entries: dict = {}

    def store(self, tenant_id: str, request_id: str, response: dict) -> None:
        self.entries[(tenant_id, request_id)] = response
        while len(self.entries) > MAX_CACHE_ENTRIES:
            oldest = next(iter(self.entries))
            del self.entries[oldest]

    def lookup(self, tenant_id: str, request_id: str):
        key = (tenant_id, request_id)
        if key in self.entries:
            return self.entries[key]
        if request_id in self.entries:
            return self.entries[request_id]
        return None

    def rebuild(self, entries: dict) -> None:
        for key, entry in entries.items():
            self.entries[key] = response_from_entry(entry)
        while len(self.entries) > MAX_CACHE_ENTRIES:
            oldest = next(iter(self.entries))
            del self.entries[oldest]

    def state(self) -> list:
        return [
            {"key": str(key), "response": response}
            for key, response in sorted(self.entries.items(), key=lambda kv: str(kv[0]))
        ]


class BookingNode:
    def __init__(self, node_id: str, peers: list[str]) -> None:
        self.node_id = node_id
        self.peers = peers
        self.role = "follower"
        self.term = 1
        self.log: list[dict] = []
        self.commit_index = 0
        self.last_applied = 0
        self.bookings: defaultdict[str, defaultdict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.cache = ResponseCache()
        self.alive = True

    def become_leader(self, term: int) -> None:
        self.role = "leader"
        self.term = term

    def become_follower(self, term: int | None = None) -> None:
        self.role = "follower"
        if term is not None:
            self.term = term

    def next_index(self) -> int:
        return len(self.log) + 1

    def append_entry(self, entry: dict) -> None:
        if entry["index"] != self.next_index():
            raise ValueError(f"{self.node_id} cannot append index {entry['index']} at {self.next_index()}")
        self.log.append(entry)

    def commit_to(self, index: int) -> None:
        self.commit_index = max(self.commit_index, min(index, len(self.log)))
        while self.last_applied < self.commit_index:
            self._apply(self.log[self.last_applied])
            self.last_applied += 1

    def _apply(self, entry: dict) -> None:
        if entry["status"] != "ok":
            return
        self.bookings[entry["tenant_id"]][entry["resource"]] += entry["quantity"]

    def propose(self, tenant_id: str, request_id: str, resource: str, quantity: int):
        if self.role != "leader":
            raise RuntimeError(f"{self.node_id} is not leader")
        cached = self.cache.lookup(tenant_id, request_id)
        if cached is not None:
            return cached, None
        entry = {
            "index": self.next_index(),
            "term": self.term,
            "kind": "book",
            "tenant_id": tenant_id,
            "request_id": request_id,
            "resource": resource,
            "quantity": quantity,
            "booking_id": f"{tenant_id}:{request_id}",
            "status": "ok" if quantity > 0 else "rejected",
        }
        return None, entry

    def store(self, entry: dict) -> None:
        self.cache.store(entry["tenant_id"], entry["request_id"], response_from_entry(entry))

    def response_for_request(self, request_id: str):
        return self.cache.lookup(None, request_id)

    def restore(self, log: list[dict], commit_index: int | None = None) -> None:
        self.log = [dict(entry) for entry in log]
        self.commit_index = commit_index if commit_index is not None else len(self.log)
        self.last_applied = 0
        self.bookings.clear()
        for entry in self.log:
            self._apply(entry)
            self.last_applied += 1
        self.cache = ResponseCache()

    def state(self) -> dict:
        return {
            "node_id": self.node_id,
            "role": self.role,
            "term": self.term,
            "alive": self.alive,
            "commit_index": self.commit_index,
            "last_applied": self.last_applied,
            "log_length": len(self.log),
            "bookings": {tenant: dict(resources) for tenant, resources in sorted(self.bookings.items())},
            "cache": self.cache.state(),
        }
