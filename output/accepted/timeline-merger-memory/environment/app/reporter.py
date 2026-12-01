"""Timeline analytics for merged event streams."""

import json
from typing import Dict, List


def _entry(event: dict) -> dict:
    return {
        "timestamp": event["timestamp"],
        "group_id": event["group_id"],
        "event_id": event["event_id"],
        "seq": event["seq"],
        "group_size": event["group_size"],
    }


def scan_timestamp(output_path: str):
    """Yield the entries sharing each timestamp in timeline order."""
    current_timestamp = None
    current: List[dict] = []
    with open(output_path, "r") as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            if event["timestamp"] != current_timestamp:
                if current:
                    yield current
                current_timestamp = event["timestamp"]
                current = []
            current.append(_entry(event))
    if current:
        yield current


def scan_conflicts(output_path: str) -> List[Dict]:
    conflicts = []
    for entries in scan_timestamp(output_path):
        groups = sorted(set(entry["group_id"] for entry in entries))
        if len(groups) < 2:
            continue
        sizes = {entry["group_id"]: entry["group_size"] for entry in entries}
        winner = entries[0]
        conflicts.append({
            "timestamp": entries[0]["timestamp"],
            "winner_group": winner["group_id"],
            "winner_size": winner["group_size"],
            "participants": groups,
            "participant_sizes": sizes,
            "event_count": len(entries),
        })
    return conflicts


def write_conflict_report(output_path: str, report_path: str) -> int:
    conflicts = scan_conflicts(output_path)
    with open(report_path, "w") as stream:
        for conflict in conflicts:
            stream.write(json.dumps(conflict, separators=(",", ":")) + "\n")
    return len(conflicts)


def verify_tie_break(output_path: str) -> bool:
    """Check that every cross-group tie is led by a largest participant group."""
    for conflict in scan_conflicts(output_path):
        largest = max(conflict["participant_sizes"].values())
        if conflict["winner_size"] != largest:
            return False
    return True
