"""Command-line service for building timeline reports."""

import argparse
import json
import resource
import sys

from merger import process
from reporter import verify_tie_break, write_conflict_report


def _add_path_argument(parser, name, required=True):
    parser.add_argument(name, required=required)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="timeline-service",
        description="Merge ordered source chunks and produce timeline reports.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    merge = commands.add_parser(
        "merge", help="Build a merged timeline and its conflict report."
    )
    _add_path_argument(merge, "--input")
    _add_path_argument(merge, "--output")
    _add_path_argument(merge, "--report")
    merge.add_argument("--memory-budget-mib", type=float, required=True)

    verify = commands.add_parser(
        "verify", help="Check tie ordering in an existing timeline."
    )
    _add_path_argument(verify, "--output")
    return parser


def _count_lines(path):
    total = 0
    with open(path, "r") as f:
        for line in f:
            if line.strip():
                total += 1
    return total


def run_merge(args):
    process(args.input, args.output)
    conflicts = write_conflict_report(args.output, args.report)
    peak_rss_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    status = "complete" if peak_rss_mib <= args.memory_budget_mib else "budget_exceeded"
    summary = {
        "status": status,
        "input": args.input,
        "output": args.output,
        "report": args.report,
        "events": _count_lines(args.output),
        "conflicts": conflicts,
        "peak_rss_mib": round(peak_rss_mib, 3),
        "memory_budget_mib": args.memory_budget_mib,
    }
    print(json.dumps(summary, separators=(",", ":"), sort_keys=True))
    return 0 if status == "complete" else 1


def run_verify(args):
    if not verify_tie_break(args.output):
        print(json.dumps({"status": "invalid"}), file=sys.stderr)
        return 2
    print(json.dumps({"status": "valid"}))
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "merge":
        return run_merge(args)
    if args.command == "verify":
        return run_verify(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
