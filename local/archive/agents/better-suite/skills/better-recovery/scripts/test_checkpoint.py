#!/usr/bin/env python3
"""Self-check for checkpoint.py. Run: python test_checkpoint.py"""
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
import io
import json
import subprocess
import sys
import tempfile
import unittest

import checkpoint


def operation(name="import-1", status="unknown", **extra):
    return {
        "id":          name,
        "description": "submit the staging import",
        "target":      "staging",
        "status":      status,
        **extra,
    }


def state(*operations, **extra):
    return {
        "schema_version":   1,
        "project_id":       "P",
        "task_id":          "T",
        "requirement_refs": ["task.md#criteria"],
        "operations":       list(operations),
        "resume_note":      "query the import by correlation reference",
        **extra,
    }


KILLED_SAVE = """
import os, sys
sys.path.insert(0, sys.argv[1])
import checkpoint
checkpoint.os.replace = lambda *paths: os._exit(9)
checkpoint.main(["save", sys.argv[2], sys.argv[3]])
"""


class Checkpoint(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path   = self.folder / "checkpoint.json"
        self.input  = self.folder / "input.json"

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                code = checkpoint.main([str(arg) for arg in args])
            except SystemExit as stop:
                code = stop.code
        return code, json.loads(out.getvalue())

    def save(self, data):
        self.input.write_text(json.dumps(data), encoding="utf-8")
        return self.run_cli("save", self.path, self.input)

    def reject(self, data, fragment):
        code, report = self.save(data)
        self.assertEqual((code, report["status"]), (1, "invalid"))
        self.assertIn(fragment, report["error"])

    def test_round_trip_with_an_unknown_intent(self):
        data = state(operation(query_ref="corr-7"), plan_ref="plan.json")
        self.assertEqual(self.save(data)[0], 0)
        code, report = self.run_cli("read", self.path)
        self.assertEqual(
            (code, report["status"], report["checkpoint"]), (0, "ok", data),
        )
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_read_failures(self):
        self.assertEqual(self.run_cli("read", self.path)[0], 1)
        self.assertEqual(self.run_cli("read", self.folder / "no" / "x.json")[0], 2)
        self.assertEqual(self.run_cli("read", self.folder)[0], 2)
        self.path.write_text("{", encoding="utf-8")
        self.assertEqual(self.run_cli("read", self.path)[0], 1)
        self.assertEqual(self.run_cli("read")[0], 2)

    def test_identity_cannot_change(self):
        self.save(state())
        code, report = self.save(state(task_id="OTHER"))
        self.assertEqual((code, report["status"]), (3, "conflict"))
        self.assertEqual(self.run_cli("read", self.path)[1]["checkpoint"], state())

    def test_corrupt_checkpoint_is_not_overwritten(self):
        self.path.write_text("{", encoding="utf-8")
        self.assertEqual(self.save(state())[0], 1)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{")

    def test_outcomes_need_evidence(self):
        for status in ("applied", "unapplied"):
            self.reject(state(operation(status=status)), "evidence_ref")
            done = operation(status=status, evidence_ref="receipt")
            self.assertEqual(self.save(state(done))[0], 0)
        self.reject(state(operation(status="maybe")), "one of")

    def test_closing_an_idempotent_retry(self):
        first = operation()
        retry = operation(
            "import-2", "applied", evidence_ref="receipt", prior_attempt_id="import-1",
        )
        self.reject(state(first, retry, resume_note=None), "disposition_ref")
        first["disposition_ref"] = "owner note 4"
        self.assertEqual(self.save(state(first, retry, resume_note=None))[0], 0)

    def test_bad_content(self):
        self.reject([], "must be an object")
        self.reject(state(schema_version=2), "schema_version")
        self.reject(state(schema_version=True), "schema_version")
        self.reject(state(password="x"), "not a known field")
        self.reject(state(None), "must be an object")
        self.reject(state(operation(), operation()), "repeats")
        self.reject(state(operation(prior_attempt_id="z")), "no earlier operation")
        self.reject(state(resume_note=""), "resume_note")

    def test_missing_input_and_failed_replace(self):
        self.save(state())
        self.assertEqual(self.run_cli("save", self.path, self.folder / "no")[0], 2)
        with mock.patch.object(checkpoint.os, "replace", side_effect=PermissionError):
            code, report = self.save(state(operation()))
        self.assertEqual((code, report["status"]), (2, "unavailable"))
        self.assertEqual(self.run_cli("read", self.path)[1]["checkpoint"], state())
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_killed_save_keeps_the_old_checkpoint(self):
        self.save(state())
        self.input.write_text(json.dumps(state(operation())), encoding="utf-8")
        scripts = str(Path(__file__).parent)
        run = subprocess.run(
            [sys.executable, "-B", "-c", KILLED_SAVE, scripts, self.path, self.input],
            check=False,
        )
        self.assertEqual(run.returncode, 9)
        self.assertEqual(self.run_cli("read", self.path)[1]["checkpoint"], state())


if __name__ == "__main__":
    unittest.main()
