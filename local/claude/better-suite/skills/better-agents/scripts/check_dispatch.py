#!/usr/bin/env python3
"""Check whether proposed worker assignments may be dispatched now.

Usage: python check_dispatch.py ASSIGNMENTS

Prints JSON with ``findings``, each naming the assignment IDs involved. Exits
0 when every proposed assignment may start, 1 for invalid content, 2 when the
input could not be read, and 3 when valid assignments conflict with current
state. Declared paths are compared as text, so symlinks and indirect writes
stay with the agent.
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
import argparse
import json
import sys
import unicodedata


STATES   = ("pending", "active", "submitted", "accepted", "blocked")
REQUIRED = ("id", "mode", "requires", "state", "writes", "resources")
LISTS    = ("requires", "writes", "resources")
PARENT   = "parent"


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        emit([{"ids": [], "message": message}])
        sys.exit(2)


def emit(findings: list[dict[str, Any]]) -> None:
    """Print the report."""
    print(json.dumps({"findings": findings}, indent=2))


def is_text(value: Any) -> bool:
    """Return whether a value is a nonempty string."""
    return isinstance(value, str) and bool(value.strip())


def one_of(options: Iterable[str]) -> str:
    """Return the rule that names every allowed value."""
    return "must be one of " + ", ".join(options)


def is_count(value: Any) -> bool:
    """Return whether a value is a positive integer."""
    return type(value) is int and value > 0


def split_path(text: str) -> tuple[str, ...] | None:
    """Return the comparable parts of a project-relative path.

    Returns
    -------
    `tuple[str, ...]` | `None`
        Empty for ``.``, the project root. `None` when the path is absolute,
        traverses upward, uses a wildcard, or is not in canonical form.
    """
    if text == ".":
        return ()
    if any(mark in text for mark in "\\:*?"):
        return None
    parts = text.split("/")
    if any(not part or part != part.strip() or part.endswith(".") for part in parts):
        return None
    return tuple(unicodedata.normalize("NFC", part).casefold() for part in parts)


def overlaps(left: str, right: str) -> bool:
    """Return whether two valid paths are equal or one contains the other."""
    first  = split_path(left) or ()
    second = split_path(right) or ()
    return all(a == b for a, b in zip(first, second))


def find_cycle(assignments: dict[str, dict[str, Any]]) -> list[str]:
    """Return the IDs on a cycle or downstream of one."""
    waiting = {name: set(row["requires"]) for name, row in assignments.items()}
    while free := [name for name, needs in waiting.items() if not needs]:
        for name in free:
            del waiting[name]
        for needs in waiting.values():
            needs.difference_update(free)
    return sorted(waiting)


def check_row(row: Any) -> list[str]:
    """Return what is wrong with one assignment's own fields."""
    if not isinstance(row, dict):
        return ["assignment must be an object"]
    wrong = [f"{name} is required" for name in REQUIRED if name not in row]
    wrong += [f"{name} is not a known field"
              for name in row if name not in (*REQUIRED, "reserved")]
    for name in LISTS:
        values = row.get(name, [])
        if not isinstance(values, list) or not all(map(is_text, values)):
            wrong.append(f"{name} must be an array of nonempty strings")
    if not is_text(row.get("id")):
        wrong.append("id must be a nonempty string")
    if row.get("mode") not in ("read", "write"):
        wrong.append("mode must be read or write")
    if row.get("state") not in STATES:
        wrong.append(f"state {one_of(STATES)}")
    if wrong:
        return wrong
    if row["mode"] == "read":
        if row["writes"] or row["resources"] or row.get("reserved"):
            wrong.append("a read assignment cannot declare writes, resources, "
                         "or a reservation")
        return wrong
    if not isinstance(row.get("reserved"), bool):
        wrong.append("reserved must be true or false for a writer")
    elif row["state"] == "active" and not row["reserved"]:
        wrong.append("an active writer must hold its reservation")
    if not row["writes"] and not row["resources"]:
        wrong.append("a writer must declare a path or resource")
    wrong += [f"{path!r} is not a canonical project-relative path"
              for path in row["writes"] if split_path(path) is None]
    return wrong


def validate(data: Any) -> list[dict[str, Any]]:
    """Return every finding about the content itself."""
    findings: list[dict[str, Any]] = []

    def add(message: str, *ids: str) -> None:
        findings.append({"ids": list(ids), "message": message})

    if not isinstance(data, dict):
        add("input must be an object")
        return findings
    for name in data.keys() - {"max_parallel", "max_writers", "ready", "assignments"}:
        add(f"{name} is not a known field")
    if not is_count(data.get("max_parallel")):
        add("max_parallel must be a positive integer")
    if "max_writers" in data and not is_count(data["max_writers"]):
        add("max_writers must be a positive integer")
    ready = data.get("ready")
    rows  = data.get("assignments")
    if not isinstance(ready, list) or not all(map(is_text, ready)):
        add("ready must be an array of assignment IDs")
        ready = []
    if not isinstance(rows, list):
        add("assignments must be an array")
        rows = []
    known: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows):
        named = isinstance(row, dict) and is_text(row.get("id"))
        name  = row["id"] if named else f"assignments[{index}]"
        for message in check_row(row):
            add(message, name)
        if name in known:
            add("repeats an assignment ID", name)
        known[name] = row
    for name in sorted({name for name in ready if ready.count(name) > 1}):
        add("is proposed more than once", name)
    for name in dict.fromkeys(ready):
        if name == PARENT:
            add("the parent is not dispatched", name)
        elif name not in known:
            add("is proposed but not declared", name)
    if findings:
        return findings
    for name, row in known.items():
        for needed in row["requires"]:
            if needed not in known:
                add(f"requires unknown assignment {needed!r}", name)
    if not findings and (cycle := find_cycle(known)):
        add("cyclic or downstream of a cycle", *cycle)
    return findings


def find_conflicts(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return what current state forbids, given valid content."""
    findings: list[dict[str, Any]] = []
    known    = {row["id"]: row for row in data["assignments"]}
    proposed = [known[name] for name in data["ready"]]

    def add(message: str, *ids: str) -> None:
        findings.append({"ids": list(ids), "message": message})

    for row in proposed:
        state = row["state"]
        if state != "pending":
            add(f"is {state}, not pending", row["id"])
        for needed in row["requires"]:
            state = known[needed]["state"]
            if state != "accepted":
                add(f"prerequisite {needed!r} is {state}, not accepted", row["id"])

    running = [
        name
        for name, row in known.items()
        if name != PARENT and (row["state"] == "active" or name in data["ready"])
    ]
    writing = [name for name in running if known[name]["mode"] == "write"]
    if len(running) > data["max_parallel"]:
        add(f"{len(running)} workers exceed max_parallel", *running)
    if len(writing) > data.get("max_writers", len(writing)):
        add(f"{len(writing)} writing workers exceed max_writers", *writing)

    holders = [
        row
        for name, row in known.items()
        if row["mode"] == "write" and (row["reserved"] or name in data["ready"])
    ]
    for left, right in combinations(holders, 2):
        for first in left["writes"]:
            for second in right["writes"]:
                if overlaps(first, second):
                    add(f"paths overlap: {first!r} and {second!r}",
                        left["id"], right["id"])
        shared = ({name.casefold() for name in left["resources"]}
                  & {name.casefold() for name in right["resources"]})
        for name in sorted(shared):
            add(f"both use resource {name!r}", left["id"], right["id"])
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = JsonParser(description="Check proposed worker assignments.")
    parser.add_argument("assignments", type=Path)
    path = parser.parse_args(argv).assignments
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        emit([{"ids": [], "message": f"cannot read: {error}"}])
        return 2
    except ValueError as error:
        emit([{"ids": [], "message": f"not valid JSON: {error}"}])
        return 1
    if invalid := validate(data):
        emit(invalid)
        return 1
    conflicts = find_conflicts(data)
    emit(conflicts)
    return 3 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main())
