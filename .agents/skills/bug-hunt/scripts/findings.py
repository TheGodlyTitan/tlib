"""Inspect archived hunts. Use issues.py PROJECT COMMAND for live reports."""

import argparse
import sys
from pathlib import Path

from collect import check
from constants import TRACKED_FIELDS
from document import read, section
from finding import parse_findings
from tracker import load, pick


def show(path: Path, idents: list[str]) -> None:
    """Print the baseline, then each finding's tracked state and its report."""
    lines  = read(path)
    chosen = pick(load(lines), idents)

    start, end = section(lines, "Baseline")
    print("\n".join(lines[start:end]))
    for entry in chosen:
        print(f"<!-- Historical tracker state for {entry.ident}")
        for name in TRACKED_FIELDS:
            print(f"{name}: {getattr(entry, name)}")
        print("-->")
        report  = read(path.parent / entry.report)
        matches = [f for f in parse_findings(report) if f.ident == entry.ident]
        if not matches:
            raise ValueError(f"{entry.report} has no {entry.ident}")
        print("\n".join(report[matches[0].start : matches[0].end]).rstrip() + "\n")


def main() -> int:
    """Limit legacy access to inspection and format checks."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser   = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("paths", type=Path, nargs="+")
    command = commands.add_parser("show")
    command.add_argument("path", type=Path)
    command.add_argument("ids", nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "show":
            show(args.path, args.ids)
            return 0
        problems = [problem for path in args.paths for problem in check(path)]
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    if not problems:
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
