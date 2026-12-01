"""Event timeline merger for distributed log sources."""

import subprocess
import tempfile
from typing import Dict


class Event:
    __slots__ = ('timestamp', 'event_id', 'group_id', 'payload')

    def __init__(self, timestamp, event_id, group_id, payload=""):
        self.timestamp = timestamp
        self.event_id = event_id
        self.group_id = group_id
        self.payload = payload

    def sort_key(self, group_sizes):
        return (self.timestamp, -group_sizes.get(self.group_id, 0), self.event_id)

    def to_dict(self):
        return {"timestamp": self.timestamp, "event_id": self.event_id, "group_id": self.group_id, "payload": self.payload}

    @classmethod
    def from_dict(cls, d):
        return cls(d["timestamp"], d["event_id"], d["group_id"], d.get("payload", ""))


def compute_group_sizes(chunks_dir: str) -> Dict[str, int]:
    sizes: Dict[str, int] = {}
    return sizes


def process(chunks_dir: str, output_path: str, memory_budget_mib: float = 64):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="timeline_merge_") as tempdir:
        subprocess.run(
            ["bash", "/app/merge_pipeline.sh", chunks_dir, output_path, tempdir],
            check=True,
        )
