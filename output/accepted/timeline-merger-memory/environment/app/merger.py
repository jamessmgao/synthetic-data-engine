"""Event timeline merger for distributed log sources.

Merges event streams from chunk files into a single ordered timeline.
Events are ordered by timestamp, with tie-breaking by group weight
and event identifier.
"""

import json
from pathlib import Path
from typing import List, Dict, Tuple


class Event:
    __slots__ = ('timestamp', 'event_id', 'group_id', 'payload')

    def __init__(self, timestamp: int, event_id: str, group_id: str, payload: str = ""):
        self.timestamp = timestamp
        self.event_id = event_id
        self.group_id = group_id
        self.payload = payload

    def sort_key(self, group_sizes: Dict[str, int]) -> Tuple:
        return (self.timestamp, -group_sizes.get(self.group_id, 0), self.event_id)

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "event_id": self.event_id,
            "group_id": self.group_id,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Event":
        return cls(d["timestamp"], d["event_id"], d["group_id"], d.get("payload", ""))


def load_chunk(path) -> List[Event]:
    events = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(Event.from_dict(json.loads(line)))
    return events


def gather_timeline(chunks_dir: str) -> List[Event]:
    all_events = []
    for cf in sorted(Path(chunks_dir).glob("chunk_*.jsonl")):
        all_events.extend(load_chunk(cf))
    return all_events


def compute_group_sizes(events) -> Dict[str, int]:
    sizes: Dict[str, int] = {}
    for e in events:
        sizes[e.group_id] = sizes.get(e.group_id, 0) + 1
    return sizes


def merge_events(chunks_dir: str) -> Tuple[List[Event], Dict[str, int]]:
    all_events = gather_timeline(chunks_dir)
    group_sizes = compute_group_sizes(all_events)
    all_events.sort(key=lambda e: e.sort_key(group_sizes))
    return all_events, group_sizes


def write_output(events: List[Event], group_sizes: Dict[str, int], output_path: str):
    with open(output_path, "w") as f:
        for i, e in enumerate(events):
            d = e.to_dict()
            d["seq"] = i
            d["group_size"] = group_sizes.get(e.group_id, 0)
            f.write(json.dumps(d, separators=(',', ':')) + "\n")


def process(chunks_dir: str, output_path: str, memory_budget_mib: float = 64):
    events, group_sizes = merge_events(chunks_dir)
    write_output(events, group_sizes, output_path)
