"""Create, collect, check, read and update a hunt.

Usage, from the repository root:
    python findings.py new <hunts-dir> <scope>
    python findings.py prepare <run-dir>
    python findings.py approve <run-dir>
    python findings.py lesson <run-dir> <text>
    python findings.py check <run-dir or module report>...
    python findings.py combine <run-dir>
    python findings.py complete <run-dir>
    python findings.py add <findings.md> <draft>
    python findings.py show <findings.md> <ID>...
    python findings.py set <findings.md> <ID>... --<field> <text>
    python findings.py assign <findings.md> <area>... --fixer <model>
    python findings.py plan <findings.md> [--only serious,high or IDs]

Exit codes: 0 clean; 1 problems found; 2 bad usage or input.
"""

import argparse
import sys
from pathlib import Path

from areas import assigned, fixer_of, load_areas, store_areas
from checks import check_tracker
from collect import add, check, combine, complete
from constants import COMPLETE, EDITABLE, MODELS, MOVES, SEVERITIES
from document import header, read, section, words_in, write
from finding import parse_findings
from lanes import make_lanes, select
from prepare import approve, lesson, new, prepare
from repo import is_on_branch
from tracker import load, pick, store, tracked


def show(path: Path, idents: list[str]) -> list[str]:
    """Print the baseline, then each finding's tracked state and its report."""
    lines  = read(path)
    chosen = pick(load(lines), idents)

    start, end = section(lines, "Baseline")
    print("\n".join(lines[start:end]))
    for entry in chosen:
        print(f"<!-- State from findings.md, which wins over the report. {entry.ident}")
        for name in EDITABLE:
            print(f"{name}: {getattr(entry, name)}")
        print("-->")
        report  = read(path.parent / entry.report)
        matches = [f for f in parse_findings(report) if f.ident == entry.ident]
        if not matches:
            raise ValueError(f"{entry.report} has no {entry.ident}")
        print("\n".join(report[matches[0].start : matches[0].end]).rstrip() + "\n")
    return []


def change(path: Path, idents: list[str], values: dict[str, str]) -> list[str]:
    """Set fields on the named rows."""
    entries = tracked(path)
    before  = check_tracker(entries)
    for commit in words_in(values.get("commit", "none")):
        if not is_on_branch(path.parent, commit):
            return [f"commit {commit} is not on the branch checked out here"]
    # An answer to an earlier question must not approve a new one.
    if "question" in values:
        values = {"answer": "none"} | values
    chosen = pick(entries, idents)
    if "status" in values:
        moved = [entry for entry in chosen if entry.status != values["status"]]
        if wrong := [e for e in moved if values["status"] not in MOVES[e.status]]:
            return [
                f"{entry.ident}: {entry.status} cannot become {values["status"]}"
                for entry in wrong
            ]
    for entry in chosen:
        for name, value in values.items():
            setattr(entry, name, " ".join(value.split()) or "none")
    if problems := [p for p in check_tracker(entries) if p not in before]:
        return problems
    write(path, store(read(path), entries))
    return []


def assign(path: Path, names: list[str], model: str) -> list[str]:
    """Set the model that fixes the findings of some areas."""
    lines   = read(path)
    areas   = load_areas(lines)
    by_name = {key: area for area in areas for key in (area.name, area.number)}
    if unknown := [name for name in names if name not in by_name]:
        raise ValueError(f"unknown area: {", ".join(unknown)}")
    for name in names:
        by_name[name].fixer = model
    write(path, store_areas(lines, areas))
    return []


def plan(path: Path, only: str) -> list[str]:
    """Print the lanes that can be fixed at the same time."""
    lines = read(path)
    if header(lines, "Status") != COMPLETE:
        return ["the hunt is not complete: run bug-hunt again to resume it"]
    entries = tracked(path)
    if problems := check_tracker(entries):
        return problems
    wanted = set(words_in(only))
    pick(entries, sorted(wanted - set(SEVERITIES)))
    areas, _ = assigned(lines)
    ready, skipped = select(entries, wanted)
    for number, lane in enumerate(make_lanes(ready), 1):
        print(f"Lane {number}")
        for step, batch in enumerate(lane, 1):
            files = sorted({name for entry in batch for name in entry.files})
            print(f"  batch {number}.{step}: {" ".join(e.ident for e in batch)}")
            model = fixer_of(areas, {entry.module for entry in batch})
            print(f"    fixer: {model or "none, run assign"}")
            print(f"    files: {" ".join(files)}")
    if not ready:
        print("nothing to fix")
    for ident, reason in skipped.items():
        print(f"not planned: {ident}, {reason}")
    return []


def parse_args() -> argparse.Namespace:
    """Return the parsed command line."""
    parser   = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    command  = commands.add_parser("new")
    command.add_argument("path", type=Path)
    command.add_argument("scope")
    commands.add_parser("check").add_argument("paths", type=Path, nargs="+")
    for name in ("prepare", "approve", "combine", "complete"):
        commands.add_parser(name).add_argument("path", type=Path)
    command = commands.add_parser("lesson")
    command.add_argument("path", type=Path)
    command.add_argument("text")
    command = commands.add_parser("add")
    command.add_argument("path", type=Path)
    command.add_argument("draft", type=Path)
    command = commands.add_parser("show")
    command.add_argument("path", type=Path)
    command.add_argument("ids", nargs="+")
    command = commands.add_parser("set")
    command.add_argument("path", type=Path)
    command.add_argument("ids", nargs="+")
    for name in EDITABLE:
        command.add_argument(f"--{name}")
    command = commands.add_parser("assign")
    command.add_argument("path", type=Path)
    command.add_argument("areas", nargs="+")
    command.add_argument("--fixer", choices=MODELS, required=True)
    command = commands.add_parser("plan")
    command.add_argument("path", type=Path)
    command.add_argument("--only", default="")
    return parser.parse_args()


def run_command(args: argparse.Namespace) -> list[str]:
    """Run the chosen command and return its problems."""
    match args.command:
        case "new":
            return new(args.path, args.scope)
        case "prepare":
            return prepare(args.path)
        case "approve":
            return approve(args.path)
        case "lesson":
            return lesson(args.path, args.text)
        case "check":
            return [problem for path in args.paths for problem in check(path)]
        case "combine":
            return combine(args.path)
        case "complete":
            return complete(args.path)
        case "add":
            return add(args.path, args.draft)
        case "show":
            return show(args.path, args.ids)
        case "assign":
            return assign(args.path, args.areas, args.fixer)
        case "plan":
            return plan(args.path, args.only)
    values = {name: getattr(args, name) for name in EDITABLE}
    values = {name: value for name, value in values.items() if value is not None}
    if not values:
        raise ValueError("set needs at least one field, such as --status")
    return change(args.path, args.ids, values)


def main() -> int:
    """Run one command and return the exit code."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    args = parse_args()
    try:
        problems = run_command(args)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    if not problems and args.command not in ("new", "prepare", "show", "plan"):
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
