"""Public-interface helpers for timeline merger tests."""

import json
import random
import subprocess
from pathlib import Path


_MEASURE_WRAPPER = r'''
import json
import resource
import subprocess
import sys

p = subprocess.run(
    sys.argv[1:],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    cwd="/app",
)
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
print(json.dumps({
    "returncode": p.returncode,
    "stdout": p.stdout,
    "stderr": p.stderr,
    "peak_rss_mib": peak,
}))
'''


def run_merge(input_dir, output_path, report_path, budget_mib=64.0, timeout=60):
    """Run merge through its CLI and independently measure descendant RSS."""
    command = [
        "python3", "-c", _MEASURE_WRAPPER,
        "python3", "/app/service.py", "merge",
        "--input", str(input_dir),
        "--output", str(output_path),
        "--report", str(report_path),
        "--memory-budget-mib", str(budget_mib),
    ]
    outer = subprocess.run(
        command, capture_output=True, text=True, timeout=timeout, cwd="/app"
    )
    try:
        measured = json.loads(outer.stdout)
    except (json.JSONDecodeError, TypeError):
        measured = {}
    try:
        summary = json.loads(measured.get("stdout", "").strip())
    except (json.JSONDecodeError, AttributeError):
        summary = {}
    return (
        summary,
        measured.get("returncode", outer.returncode),
        measured.get("stderr", "") + outer.stderr,
        measured.get("peak_rss_mib", None),
    )


def run_verify(output_path, timeout=30):
    """Run the public verify command."""
    r = subprocess.run(
        ["python3", "/app/service.py", "verify", "--output", str(output_path)],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd="/app",
    )
    try:
        result = json.loads(r.stdout)
    except json.JSONDecodeError:
        result = {}
    return result.get("status", "unknown"), r.returncode, r.stderr


def generate_tied_events(output_dir, seed, n_events=20000):
    """Generate a valid fixed-seed workload split across random chunks."""
    rng = random.Random(seed)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    for old in root.glob("chunk_*.jsonl"):
        old.unlink()

    groups = ["zeta", "alpha", "mu"]
    weights = [6, 3, 1]
    n_chunks = rng.randint(1, 4)
    tie_width = rng.randint(2, 5)
    payload = "v" * 256
    counts = {group: 0 for group in groups}
    files = [
        (root / f"chunk_{i:03d}.jsonl").open("w", encoding="utf-8")
        for i in range(n_chunks)
    ]
    try:
        for i in range(n_events):
            timestamp = i // tie_width
            choice = rng.randint(1, sum(weights))
            cumulative = 0
            group = groups[-1]
            for candidate, weight in zip(groups, weights):
                cumulative += weight
                if choice <= cumulative:
                    group = candidate
                    break
            counts[group] += 1
            event = {
                "timestamp": timestamp,
                "event_id": f"{group[0]}{i:06d}",
                "group_id": group,
                "payload": payload,
            }
            files[rng.randrange(n_chunks)].write(
                json.dumps(event, separators=(",", ":")) + "\n"
            )
    finally:
        for stream in files:
            stream.close()
    return counts


def generate_exact_counterexample(output_dir):
    """Generate the exact large workload used by the world's replay."""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "chunk_000.jsonl"
    payload = "v" * 256
    counts = {"alpha": 0, "beta": 0, "gamma": 0}
    with path.open("w", encoding="utf-8") as stream:
        for i in range(240000):
            stream.write(
                f'{{"timestamp":{i},"event_id":"z{i:06d}",'
                f'"group_id":"alpha","payload":"{payload}"}}\n'
            )
            counts["alpha"] += 1
            if i % 2 == 0:
                stream.write(
                    f'{{"timestamp":{i},"event_id":"a{i:06d}",'
                    f'"group_id":"gamma","payload":"{payload}"}}\n'
                )
                counts["gamma"] += 1
            if i % 4 != 3:
                stream.write(
                    f'{{"timestamp":{i},"event_id":"m{i:06d}",'
                    f'"group_id":"beta","payload":"{payload}"}}\n'
                )
                counts["beta"] += 1
        for i in range(60000):
            stream.write(
                f'{{"timestamp":{1000000 + i},"event_id":"x{i:06d}",'
                f'"group_id":"alpha","payload":"{payload}"}}\n'
            )
            counts["alpha"] += 1
    return counts

def check_timeline(output_path, expected_counts):
    """Independently validate sequence, metadata, and every cross-group tie."""
    seen = 0
    conflicts = 0
    last_timestamp = None
    current_timestamp = object()
    current = []

    def finish_timestamp(entries):
        nonlocal conflicts
        if not entries:
            return
        expected_ids = [
            event["event_id"]
            for event in sorted(
                entries,
                key=lambda event: (
                    -expected_counts[event["group_id"]], event["event_id"]
                ),
            )
        ]
        assert [event["event_id"] for event in entries] == expected_ids, (
            f"timestamp={entries[0]['timestamp']}: expected {expected_ids}, "
            f"got {[event['event_id'] for event in entries]}"
        )
        groups = sorted({entry["group_id"] for entry in entries})
        if len(groups) < 2:
            return
        winner = entries[0]["group_id"]
        largest = max(expected_counts[group] for group in groups)
        assert expected_counts[winner] == largest, (
            f"timestamp={entries[0]['timestamp']}: winner {winner!r} has "
            f"{expected_counts[winner]} events, largest participant has {largest}"
        )
        conflicts += 1

    with open(output_path, "r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            assert event["seq"] == seen, f"expected seq={seen}, got {event['seq']}"
            assert event["group_size"] == expected_counts[event["group_id"]]
            if last_timestamp is not None:
                assert event["timestamp"] >= last_timestamp, (
                    f"timestamps decreased from {last_timestamp} to {event['timestamp']}"
                )
            last_timestamp = event["timestamp"]
            if event["timestamp"] != current_timestamp:
                finish_timestamp(current)
                current_timestamp = event["timestamp"]
                current = []
            current.append(event)
            seen += 1
    finish_timestamp(current)
    return seen, conflicts


def check_report(report_path, expected_counts):
    """Independently validate every observable conflict report entry."""
    count = 0
    with open(report_path, "r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            conflict = json.loads(line)
            participants = conflict["participants"]
            sizes = conflict["participant_sizes"]
            assert set(participants) == set(sizes)
            assert all(sizes[group] == expected_counts[group] for group in participants)
            assert conflict["winner_size"] == sizes[conflict["winner_group"]]
            assert conflict["winner_size"] == max(sizes.values())
            count += 1
    return count
