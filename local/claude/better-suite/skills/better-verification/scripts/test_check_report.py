#!/usr/bin/env python3
"""Self-check for check_report.py. Run: python test_check_report.py"""
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
import copy
import io
import json
import tempfile
import unittest

import check_report


def observe(target="T1", **extra):
    return {"observed_target": target, "source": "cmd", "observation": "ok", **extra}


REQUEST = {
    "scope":    "export",
    "target":   "T1",
    "criteria": [
        {"id": "A", "requirement": "one line per record", "required": True},
        {"id": "B", "requirement": "fast", "required": False, "source": "owner"},
    ],
    "prior_evidence": [{"criterion_id": "A", **observe("T0")}],
}
RESULT = {
    "scope":   "export",
    "target":  "T1",
    "verdict": "pass",
    "results": [
        {"id": "A", "status": "pass", "evidence": [observe()]},
        {"id": "B", "status": "fail", "evidence": [observe()]},
    ],
}


def gap(status, **extra):
    return {"id": "A", "status": status, "evidence": [], **extra}


class CheckReport(unittest.TestCase):
    def setUp(self):
        self.request = copy.deepcopy(REQUEST)
        self.result  = copy.deepcopy(RESULT)
        self.rows    = self.result["results"]

    def expect(self, verdict, fragment=None):
        actual, findings = check_report.check(self.request, self.result)
        self.assertEqual(actual, verdict, findings)
        if fragment:
            self.assertIn(fragment, json.dumps(findings))

    def test_failed_advisory_row_leaves_a_pass(self):
        self.expect("pass")

    def test_required_failure_beats_a_gap(self):
        self.request["criteria"][1]["required"] = True
        self.rows[0] = gap("blocked", note="no fixture")
        self.result["verdict"] = "fail"
        self.expect("fail")

    def test_blocked_or_unverified_is_incomplete(self):
        for status in ("blocked", "unverified"):
            self.rows[0] = gap(status, note="why")
            self.result["verdict"] = "incomplete"
            self.expect("incomplete")
            self.result["verdict"] = "pass"
            self.expect(None, "the rows support")

    def test_gap_needs_a_note_and_pass_needs_evidence(self):
        self.rows[0] = gap("blocked")
        self.expect(None, "is required for blocked")
        self.rows[0] = gap("pass")
        self.expect(None, "cannot be empty")

    def test_stale_target_is_rejected_and_a_fresh_request_passes(self):
        self.request["target"] = "T2"
        self.expect(None, "does not match the request")
        self.result["target"] = "T2"
        for row in self.rows:
            row["evidence"] = [observe("T2")]
        self.expect("pass")

    def test_other_target_needs_an_equivalence_reason(self):
        self.rows[0]["evidence"] = [observe("T0")]
        self.expect(None, "observed target differs")
        self.rows[0]["evidence"] = [observe("T0", equivalence_reason="same tree")]
        self.expect("pass")

    def test_rows_match_criteria_exactly(self):
        row = self.rows.pop()
        self.expect(None, "has no row for")
        self.rows += [row, copy.deepcopy(row)]
        self.expect(None, "repeats")
        self.rows[-1]["id"] = "Z"
        self.expect(None, "unknown criterion")

    def test_unknown_fields_and_prior_ids(self):
        self.request["prior_evidence"][0]["criterion_id"] = "Z"
        self.expect(None, "unknown criterion")
        self.request["prior_evidence"] = []
        self.result["confidence"] = "high"
        self.expect(None, "not a known field")

    def test_needs_a_required_criterion(self):
        self.request["criteria"][0]["required"] = False
        self.expect(None, "at least one required")

    def test_wrong_types_are_findings(self):
        for value in (None, [], "x", {"criteria": 3}, {"criteria": [None]}):
            self.assertIsNone(check_report.check(value, self.result)[0])
            self.assertIsNone(check_report.check(self.request, value)[0])
        self.rows[0]["status"] = ["pass"]
        self.rows[0]["id"]     = {}
        self.expect(None, "must be a nonempty string")

    def test_exit_codes(self):
        def run(*args):
            out = io.StringIO()
            with redirect_stdout(out):
                try:
                    code = check_report.main([str(arg) for arg in args])
                except SystemExit as stop:
                    code = stop.code
            return code, json.loads(out.getvalue())["verdict"]

        with tempfile.TemporaryDirectory() as folder:
            request = Path(folder, "request.json")
            result  = Path(folder, "result.json")
            request.write_text(json.dumps(self.request), encoding="utf-8-sig")
            result.write_text(json.dumps(self.result), encoding="utf-8")
            self.assertEqual(run(request, result), (0, "pass"))
            self.assertEqual(run(request, Path(folder, "absent")), (2, None))
            self.assertEqual(run(request), (2, None))
            result.write_text("{", encoding="utf-8")
            self.assertEqual(run(request, result), (1, None))


if __name__ == "__main__":
    unittest.main()
