"""Ride dispatch store: WAL, dedup table, ride assignments, and snapshots."""


class RideStore:
    """A ride dispatch store with write-ahead log, idempotency dedup,
    and snapshot-based recovery."""

    def __init__(self):
        self.wal = {}           # logical_index -> entry dict
        self.commit_index = 0   # highest committed log index (1-based)
        self.last_applied = 0   # highest applied log index
        self.dedup = {}         # request_id -> True (idempotency)
        self.rides = []         # list of ride assignment dicts
        self.next_ride_id = 1
        self.next_driver_id = 1
        self.snapshot = None    # last snapshot data
        self._snapshot_dedup = None  # dedup captured for snapshot

    def append_entry(self, request_id, pickup, dropoff):
        """Commit a dispatch request to the WAL."""
        if request_id in self.dedup:
            return True
        idx = self.commit_index + 1
        entry = {
            "index": idx,
            "request_id": request_id,
            "pickup": pickup,
            "dropoff": dropoff,
        }
        self.wal[idx] = entry
        self.commit_index = idx
        return True

    def dispatch_pending(self):
        """Dispatch all committed but unapplied WAL entries."""
        results = []
        while self.last_applied < self.commit_index:
            self.last_applied += 1
            entry = self.wal.get(self.last_applied)
            if entry is not None:
                result = self._apply_entry(entry)
                results.append(result)
        return results

    def _apply_entry(self, entry):
        """Apply a single entry."""
        request_id = entry["request_id"]
        if request_id in self.dedup:
            return None
        ride = {
            "ride_id": f"RIDE-{self.next_ride_id}",
            "request_id": request_id,
            "driver_id": f"DRIVER-{self.next_driver_id}",
            "pickup": entry["pickup"],
            "dropoff": entry["dropoff"],
            "status": "assigned",
        }
        self.next_ride_id += 1
        self.next_driver_id += 1
        self.rides.append(ride)
        self.dedup[request_id] = True
        return ride

    def prepare_snapshot(self):
        """Capture state needed for the snapshot."""
        self._snapshot_dedup = dict(self.dedup)

    def finalize_snapshot(self, cache=None):
        """Save the snapshot."""
        rides_copy = [dict(r) for r in self.rides]
        self.snapshot = {
            "index": self.commit_index,
            "last_applied": self.last_applied,
            "rides": rides_copy,
            "dedup": self._snapshot_dedup,
            "next_ride_id": self.next_ride_id,
            "next_driver_id": self.next_driver_id,
            "cache": cache or {},
        }
        self._snapshot_dedup = None
        for i in range(1, self.snapshot["index"] + 1):
            self.wal.pop(i, None)

    def recover_from_snapshot(self):
        """Recover state from the last snapshot."""
        if self.snapshot is None:
            return
        snap = self.snapshot
        surviving = {k: v for k, v in self.wal.items() if k > snap["index"]}
        self.wal = surviving
        self.commit_index = max(surviving) if surviving else snap["index"]
        self.last_applied = snap["last_applied"]
        self.rides = [dict(r) for r in snap["rides"]]
        self.dedup = dict(snap["dedup"])
        self.next_ride_id = snap["next_ride_id"]
        self.next_driver_id = snap["next_driver_id"]
        self._snapshot_dedup = None

    def get_dispatch_counts(self):
        """Return a dict of request_id -> count of ride assignments."""
        counts = {}
        for ride in self.rides:
            rid = ride["request_id"]
            counts[rid] = counts.get(rid, 0) + 1
        return counts
