#!/usr/bin/env python3
"""Check a structured plan and list the items that are ready to start.

Usage: python check_plan.py PLAN

Prints JSON with ``findings`` and ``ready``. Exits 0 for a valid plan, 1 for
invalid content, and 2 when the plan could not be read. It never opens a
reference, so whether a result really passed stays with the agent.
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterable
from pathlib import Path
import argparse
import json
import sys


ITEM_STATES = ("pending", "active", "blocked", "done", "dropped")
GATE_STATES = ("pending", "blocked", "passed")
SATISFIED   = ("done", "passed")

PLAN_FIELDS = {
    "task_id":          "text",
    "revision":         "count",
    "objective":        "text",
    "requirements_ref": "text",
    "items":            "rows",
    "gates":            "rows",
}
PLAN_OPTIONS = {"history": "rows", "closed": "flag", "closure_ref": "text"}
ITEM_FIELDS  = {
    "id":          "text",
    "objective":   "text",
    "deliverable": "text",
    "requires":    "texts",
    "state":       "text",
}
ITEM_OPTIONS = {"result_ref": "text", "note": "text", "decision_ref": "text"}
GATE_FIELDS  = {
    "id":            "text",
    "requires":      "texts",
    "scope":         "text",
    "criterion_ids": "texts",
    "state":         "text",
}
GATE_OPTIONS  = {"target": "text", "result_ref": "text", "note": "text"}
EVENT_FIELDS  = {"revision": "count", "id": "text", "from": "text", "to": "state"}
EVENT_OPTIONS = {"prior_target": "text", "prior_result_ref": "text"}

KINDS = {
    "text":  "a nonempty string",
    "texts": "an array of nonempty strings",
    "count": "a positive integer",
    "rows":  "an array",
    "flag":  "true or false",
    "state": "a state or null",
}


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        emit([{"path": "arguments", "message": message}], [])
        sys.exit(2)


def emit(findings: list[dict[str, str]], ready: list[str]) -> None:
    """Print the report."""
    print(json.dumps({"findings": findings, "ready": ready}, indent=2))


def matches(value: Any, kind: str) -> bool:
    """Return whether a value has the declared kind."""
    if kind == "text":
        return isinstance(value, str) and bool(value.strip())
    if kind == "texts":
        return isinstance(value, list) and all(matches(v, "text") for v in value)
    if kind == "count":
        return type(value) is int and value > 0
    if kind == "rows":
        return isinstance(value, list)
    if kind == "flag":
        return isinstance(value, bool)
    return value is None or matches(value, "text")


def one_of(options: Iterable[str]) -> str:
    """Return the rule that names every allowed value."""
    return "must be one of " + ", ".join(options)


def find_cycle(nodes: dict[str, dict[str, Any]]) -> list[str]:
    """Return the IDs on a cycle or downstream of one."""
    waiting = {
        name: set(node["requires"]) & nodes.keys() for name, node in nodes.items()
    }
    while free := [name for name, needs in waiting.items() if not needs]:
        for name in free:
            del waiting[name]
        for needs in waiting.values():
            needs.difference_update(free)
    return sorted(waiting)


class PlanChecker:
    """Collect findings from one plan."""

    def __init__(self, plan: Any) -> None:
        self.plan = plan
        self.items:    dict[str, dict[str, Any]] = {}
        self.gates:    dict[str, dict[str, Any]] = {}
        self.nodes:    dict[str, dict[str, Any]] = {}
        self.findings: list[dict[str, str]] = []

    def add(self, path: str, message: str) -> None:
        """Record one finding."""
        self.findings.append({"path": path, "message": message})

    def check_fields(
        self,
        row:      Any,
        path:     str,
        required: dict[str, str],
        optional: dict[str, str],
    ) -> bool:
        """Return whether a row has the declared fields and kinds."""
        if not isinstance(row, dict):
            self.add(path, "must be an object")
            return False
        before = len(self.findings)
        known  = required | optional
        for name in required:
            if name not in row:
                self.add(f"{path}.{name}", "is required")
        for name, value in row.items():
            if name not in known:
                self.add(f"{path}.{name}", "is not a known field")
            elif not matches(value, known[name]):
                self.add(f"{path}.{name}", f"must be {KINDS[known[name]]}")
        return len(self.findings) == before

    def collect(self) -> bool:
        """Index the items and gates, returning whether every shape holds."""
        if not self.check_fields(self.plan, "plan", PLAN_FIELDS, PLAN_OPTIONS):
            return False
        groups = (
            ("items", self.items, ITEM_FIELDS, ITEM_OPTIONS, ITEM_STATES),
            ("gates", self.gates, GATE_FIELDS, GATE_OPTIONS, GATE_STATES),
        )
        for group, nodes, required, optional, states in groups:
            for index, row in enumerate(self.plan[group]):
                path = f"{group}[{index}]"
                if not self.check_fields(row, path, required, optional):
                    continue
                name = row["id"]
                if row["state"] not in states:
                    self.add(f"{path}.state", one_of(states))
                if name in self.nodes:
                    self.add(f"{path}.id", f"repeats {name!r}")
                nodes[name] = self.nodes[name] = row
        return not self.findings

    def check_records(self) -> None:
        """Check the fields each state requires."""
        needs = {
            "blocked": ("note",),
            "dropped": ("decision_ref",),
            "passed":  ("target", "result_ref"),
        }
        for name, node in self.nodes.items():
            state = node["state"]
            for field in needs.get(state, ()):
                if field not in node:
                    self.add(f"{name}.{field}", f"is required when {state}")
        for name, gate in self.gates.items():
            if not gate["criterion_ids"]:
                self.add(f"{name}.criterion_ids", "needs at least one criterion")

    def is_open(self, name: str) -> bool:
        """Return whether a known prerequisite is still unsatisfied."""
        return self.nodes[name]["state"] not in SATISFIED

    def check_order(self) -> None:
        """Check references, cycles, and progress past an open prerequisite."""
        for name, node in self.nodes.items():
            state = node["state"]
            for needed in node["requires"]:
                if needed not in self.nodes:
                    self.add(f"{name}.requires", f"unknown ID {needed!r}")
                elif state in ("active", *SATISFIED) and self.is_open(needed):
                    other = self.nodes[needed]["state"]
                    self.add(f"{name}.state", f"is {state} while {needed!r} is {other}")
        if cycle := find_cycle(self.nodes):
            self.add("plan", "cyclic or downstream of a cycle: " + ", ".join(cycle))

    def check_history(self) -> None:
        """Check each recorded transition against the state vocabularies."""
        events = [
            (f"history[{index}]", event)
            for index, event in enumerate(self.plan.get("history", []))
        ]
        events = [
            (path, event)
            for path, event in events
            if self.check_fields(event, path, EVENT_FIELDS, EVENT_OPTIONS)
        ]
        retired = {event["id"] for _, event in events if event["to"] is None}
        for path, event in events:
            name   = event["id"]
            states = ITEM_STATES if name in self.items else GATE_STATES
            if event["revision"] > self.plan["revision"]:
                self.add(f"{path}.revision", "is later than the plan revision")
            for field in ("from", "to"):
                if event[field] is not None and event[field] not in states:
                    self.add(f"{path}.{field}", one_of(states))
            if event["to"] is None and name in self.nodes:
                self.add(f"{path}.to", "null is only for a gate no longer in the plan")
            if name not in self.nodes and name not in retired:
                self.add(f"{path}.id", f"unknown ID {name!r} with no retirement")

    def check_closure(self) -> None:
        """Check that a closed plan has no open work without a disposition."""
        if not self.plan.get("closed") or "closure_ref" in self.plan:
            return
        for name, node in self.nodes.items():
            state = node["state"]
            if state not in (*SATISFIED, "dropped"):
                self.add(name, f"is {state} but closed has no closure_ref")

    def list_ready(self) -> list[str]:
        """Return pending items whose prerequisites are all satisfied."""
        if self.plan.get("closed"):
            return []
        return [
            name
            for name, item in self.items.items()
            if item["state"] == "pending"
            and not any(map(self.is_open, item["requires"]))
        ]


def check(plan: Any) -> tuple[list[dict[str, str]], list[str]]:
    """Return the findings and, when there are none, the ready item IDs."""
    checker = PlanChecker(plan)
    if checker.collect():
        checker.check_records()
        checker.check_order()
        checker.check_history()
        checker.check_closure()
    if checker.findings:
        return checker.findings, []
    return [], checker.list_ready()


def main(argv: list[str] | None = None) -> int:
    parser = JsonParser(description="Check a structured plan.")
    parser.add_argument("plan", type=Path)
    path = parser.parse_args(argv).plan
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        emit([{"path": str(path), "message": f"cannot read: {error}"}], [])
        return 2
    except ValueError as error:
        emit([{"path": str(path), "message": f"not valid JSON: {error}"}], [])
        return 1
    findings, ready = check(plan)
    emit(findings, ready)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
