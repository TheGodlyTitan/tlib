#!/usr/bin/env python3
"""Check a verification request and its result, then compute the verdict.

Usage: python check_report.py REQUEST RESULT

Prints JSON with ``verdict`` and ``findings``. Exits 0 when both documents
are valid and the declared verdict is right, 1 on invalid content, and 2 when
the input could not be read. Validates declarations only: it never runs a
check or opens an evidence source.
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterable
from pathlib import Path
import argparse
import json
import sys


STATUSES = ("pass", "fail", "blocked", "unverified")
VERDICTS = ("pass", "fail", "incomplete")
EVIDENCE = ("observed_target", "source", "observation")


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        emit(None, [{"path": "arguments", "message": message}])
        sys.exit(2)


def emit(verdict: str | None, findings: list[dict[str, str]]) -> None:
    """Print the report."""
    print(json.dumps({"verdict": verdict, "findings": findings}, indent=2))


def is_text(value: Any) -> bool:
    """Return whether a value is a nonempty string."""
    return isinstance(value, str) and bool(value.strip())


def one_of(options: Iterable[str]) -> str:
    """Return the rule that names every allowed value."""
    return "must be one of " + ", ".join(options)


class Checker:
    """Collect findings from one request and result pair."""

    def __init__(self) -> None:
        self.findings: list[dict[str, str]] = []

    def add(self, path: str, message: str) -> None:
        """Record one finding."""
        self.findings.append({"path": path, "message": message})

    def check_fields(
        self,
        row:      Any,
        path:     str,
        required: tuple[str, ...],
        optional: tuple[str, ...] = (),
        typed:    tuple[str, ...] = (),
    ) -> bool:
        """Check a row's field names and its string fields.

        Parameters
        ----------
        typed : `tuple[str, ...]`
            Fields the caller checks itself because they are not strings.

        Returns
        -------
        `bool`
            `False` when the row is not an object.
        """
        if not isinstance(row, dict):
            self.add(path, "must be an object")
            return False
        for name in required:
            if name not in row:
                self.add(f"{path}.{name}", "is required")
        for name, value in row.items():
            if name not in required + optional:
                self.add(f"{path}.{name}", "is not a known field")
            elif name not in typed and not is_text(value):
                self.add(f"{path}.{name}", "must be a nonempty string")
        return True

    def read_rows(self, parent: dict[str, Any], name: str, path: str) -> list[Any]:
        """Return an array field, or an empty list after reporting it."""
        rows = parent.get(name, [])
        if isinstance(rows, list):
            return rows
        self.add(f"{path}.{name}", "must be an array")
        return []

    def check_request(self, request: Any) -> dict[str, bool]:
        """Return each criterion ID with its required flag."""
        criteria: dict[str, bool] = {}
        if not self.check_fields(
            request,
            "request",
            ("scope", "target", "criteria"),
            ("prior_evidence",),
            ("criteria", "prior_evidence"),
        ):
            return criteria
        for index, row in enumerate(self.read_rows(request, "criteria", "request")):
            path   = f"request.criteria[{index}]"
            fields = ("id", "requirement", "required")
            if not self.check_fields(row, path, fields, ("source",), ("required",)):
                continue
            if "required" in row and not isinstance(row["required"], bool):
                self.add(f"{path}.required", "must be true or false")
            name = row.get("id")
            if is_text(name):
                if name in criteria:
                    self.add(f"{path}.id", f"repeats {name!r}")
                criteria[name] = row.get("required") is True
        if not any(criteria.values()):
            self.add("request.criteria", "needs at least one required criterion")
        prior = self.read_rows(request, "prior_evidence", "request")
        for index, row in enumerate(prior):
            path   = f"request.prior_evidence[{index}]"
            fields = ("criterion_id", *EVIDENCE)
            if self.check_fields(row, path, fields, ("equivalence_reason",)):
                name = row.get("criterion_id")
                if is_text(name) and name not in criteria:
                    self.add(f"{path}.criterion_id", f"unknown criterion {name!r}")
        return criteria

    def check_result(
        self,
        result:   Any,
        request:  Any,
        criteria: dict[str, bool],
    ) -> dict[str, str]:
        """Return each result row's status by criterion ID."""
        statuses: dict[str, str] = {}
        fields = ("scope", "target", "verdict", "results")
        if not self.check_fields(result, "result", fields, typed=("results",)):
            return statuses
        for name in ("scope", "target"):
            if isinstance(request, dict) and result.get(name) != request.get(name):
                self.add(f"result.{name}", "does not match the request")
        if is_text(result.get("verdict")) and result["verdict"] not in VERDICTS:
            self.add("result.verdict", one_of(VERDICTS))
        target = result.get("target")
        for index, row in enumerate(self.read_rows(result, "results", "result")):
            path   = f"result.results[{index}]"
            fields = ("id", "status", "evidence")
            if not self.check_fields(row, path, fields, ("note",), ("evidence",)):
                continue
            self.check_row(row, path, target)
            name = row.get("id")
            if not is_text(name):
                continue
            if name not in criteria:
                self.add(f"{path}.id", f"unknown criterion {name!r}")
            if name in statuses:
                self.add(f"{path}.id", f"repeats {name!r}")
            statuses[name] = str(row.get("status"))
        for name in criteria:
            if name not in statuses:
                self.add("result.results", f"has no row for {name!r}")
        return statuses

    def check_row(self, row: dict[str, Any], path: str, target: Any) -> None:
        """Check one result row's status, note and evidence."""
        status = row.get("status")
        if is_text(status) and status not in STATUSES:
            self.add(f"{path}.status", one_of(STATUSES))
        evidence = self.read_rows(row, "evidence", path)
        if status in ("pass", "fail") and not evidence:
            self.add(f"{path}.evidence", f"cannot be empty for {status}")
        if status in ("blocked", "unverified") and "note" not in row:
            self.add(f"{path}.note", f"is required for {status}")
        for index, item in enumerate(evidence):
            place = f"{path}.evidence[{index}]"
            if not self.check_fields(item, place, EVIDENCE, ("equivalence_reason",)):
                continue
            moved = item.get("observed_target") != target
            if moved and "equivalence_reason" not in item:
                self.add(
                    f"{place}.equivalence_reason",
                    "is required when the observed target differs",
                )


def compute_verdict(criteria: dict[str, bool], statuses: dict[str, str]) -> str:
    """Return the overall verdict from the required criteria alone."""
    required = {statuses[name] for name, needed in criteria.items() if needed}
    if "fail" in required:
        return "fail"
    return "pass" if required == {"pass"} else "incomplete"


def check(request: Any, result: Any) -> tuple[str | None, list[dict[str, str]]]:
    """Return the computed verdict, or `None` with findings."""
    checker  = Checker()
    criteria = checker.check_request(request)
    statuses = checker.check_result(result, request, criteria)
    if not checker.findings:
        verdict = compute_verdict(criteria, statuses)
        if result["verdict"] == verdict:
            return verdict, []
        checker.add("result.verdict", f"the rows support {verdict!r}")
    return None, checker.findings


def main(argv: list[str] | None = None) -> int:
    parser = JsonParser(description="Check a verification request and result.")
    parser.add_argument("request", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args(argv)
    documents: list[Any] = []
    for path in (args.request, args.result):
        try:
            documents.append(json.loads(path.read_text(encoding="utf-8-sig")))
        except OSError as error:
            emit(None, [{"path": str(path), "message": f"cannot read: {error}"}])
            return 2
        except ValueError as error:
            emit(None, [{"path": str(path), "message": f"not valid JSON: {error}"}])
            return 1
    verdict, findings = check(*documents)
    emit(verdict, findings)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
