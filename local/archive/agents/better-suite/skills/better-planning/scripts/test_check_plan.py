#!/usr/bin/env python3
"""Self-check for check_plan.py. Run: python test_check_plan.py"""
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import tempfile
import unittest

import check_plan


def item(name, state="pending", requires=(), **extra):
    return {
        "id":          name,
        "objective":   "do it",
        "deliverable": "a file",
        "requires":    list(requires),
        "state":       state,
        **extra,
    }


def gate(name, state="pending", requires=(), **extra):
    return {
        "id":            name,
        "requires":      list(requires),
        "scope":         "export",
        "criterion_ids": ["JSON-1"],
        "state":         state,
        **extra,
    }


def plan(items, gates=(), **extra):
    return {
        "task_id":          "T",
        "revision":         4,
        "objective":        "migrate",
        "requirements_ref": "task.md#criteria",
        "items":            list(items),
        "gates":            list(gates),
        **extra,
    }


PASSED = {"target": "repo:R@1:clean", "result_ref": "result.json"}
REOPEN = {
    "revision":         4,
    "id":               "G",
    "from":             "passed",
    "to":               "blocked",
    "prior_target":     "old",
    "prior_result_ref": "old.json",
}


class CheckPlan(unittest.TestCase):
    def reject(self, value, fragment):
        findings, ready = check_plan.check(value)
        self.assertEqual(ready, [])
        self.assertIn(fragment, json.dumps(findings))

    def accept(self, value, ready):
        self.assertEqual(check_plan.check(value), ([], ready))

    def test_ready_skips_the_blocked_branch(self):
        items = [item("change", "done"), item("import", requires=["G"]), item("docs")]
        held  = gate("G", "blocked", ["change"], note="staging is down")
        self.accept(plan(items, [held]), ["docs"])
        self.accept(plan(items, [gate("G", "passed", ["change"], **PASSED)]),
                    ["import", "docs"])

    def test_passed_gate_needs_target_and_result(self):
        self.reject(plan([], [gate("G", "passed")]), "result_ref")

    def test_work_cannot_pass_an_open_prerequisite(self):
        for state in ("active", "done"):
            self.reject(
                plan([item("a"), item("b", state, ["a"])]),
                f"is {state} while 'a' is pending",
            )
        early = gate("G", "passed", ["a"], **PASSED)
        self.reject(plan([item("a")], [early]), "is passed while")

    def test_reopened_gate_stops_active_dependents(self):
        held = gate("G", "blocked", note="candidate moved")
        self.reject(
            plan([item("import", "active", ["G"])], [held]),
            "is active while 'G' is blocked",
        )

    def test_dropped_work_does_not_satisfy(self):
        dropped = item("a", "dropped", decision_ref="d")
        self.accept(plan([dropped, item("b", requires=["a"])]), [])
        self.reject(plan([item("a", "dropped")]), "decision_ref")

    def test_bad_references_and_cycles(self):
        self.reject(plan([item("a", requires=["zz"])]), "unknown ID")
        self.reject(plan([item("a")], [gate("a")]), "repeats 'a'")
        loop = plan([item("a", requires=["G"])], [gate("G", requires=["a"])])
        self.reject(loop, "cyclic")
        self.reject(plan([item("a", requires=["a"])]), "cyclic")

    def test_history(self):
        held = gate("G", "blocked", note="candidate changed")
        self.accept(plan([], [held], history=[REOPEN]), [])
        self.reject(plan([], [held], history=[REOPEN | {"revision": 5}]), "later")
        self.reject(plan([], [held], history=[REOPEN | {"to": "done"}]), "one of")
        self.reject(plan([], [held], history=[REOPEN | {"to": None}]), "no longer")
        self.accept(plan([], history=[REOPEN | {"to": None}]), [])
        self.reject(plan([], history=[REOPEN]), "no retirement")
        retired = REOPEN | {"id": "a", "from": "done", "to": None}
        self.reject(plan([item("a")], history=[retired]), "no longer")

    def test_closure(self):
        self.reject(plan([item("a")], closed=True), "closure_ref")
        self.accept(plan([item("a")], closed=True, closure_ref="decision"), [])
        self.accept(plan([item("a", "done")], closed=True), [])

    def test_wrong_shapes_are_findings(self):
        self.reject(None, "must be an object")
        self.reject(plan([None]), "must be an object")
        self.reject(plan([], revision=True), "positive integer")
        self.reject(plan([], owner="me"), "not a known field")
        self.reject(plan([], [gate("G") | {"criterion_ids": []}]), "at least one")
        self.reject(plan([item("a") | {"requires": "b"}]), "array of nonempty")

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "plan.json")
            for text, code in ((json.dumps(plan([])), 0), ("{}", 1), ("{", 1)):
                path.write_text(text, encoding="utf-8")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(check_plan.main([str(path)]), code)
            path.unlink()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(check_plan.main([str(path)]), 2)


if __name__ == "__main__":
    unittest.main()
