#!/usr/bin/env python3
"""Self-check for memory.py. Run: python test_memory.py"""
from __future__ import annotations
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest import mock
import io
import json
import os
import sqlite3
import tempfile
import unittest

import memory


PROJECT = ("--project", "P")
TASK    = (*PROJECT, "--task", "T")


def claim(statement="The status endpoint takes a correlation reference.", **extra):
    return {
        "statement":   statement,
        "scope":       "project",
        "project_id":  "P",
        "confidence":  "supported",
        "source_refs": ["docs/runbook.md"],
        **extra,
    }


def task_claim(statement, **extra):
    return claim(statement, scope="task", task_id="T", **extra)


class MemoryStore(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db     = self.folder / "memory.db"
        patch       = mock.patch.dict(os.environ, {"BETTER_MEMORY_DB": str(self.db)})
        patch.start()
        self.addCleanup(patch.stop)

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                code = memory.main([str(arg) for arg in args])
            except SystemExit as stop:
                code = stop.code
        report = json.loads(out.getvalue())
        self.assertEqual(memory.CODES[report["status"]], code)
        return code, report["data"]

    def write(self, candidate):
        path = self.folder / "candidate.json"
        path.write_text(json.dumps(candidate), encoding="utf-8")
        return path

    def add(self, candidate, context=PROJECT):
        code, data = self.run_cli(*context, "add", self.write(candidate))
        self.assertEqual(code, 0)
        return data["entry"]

    def search(self, query, *args, context=PROJECT):
        data = self.run_cli("search", query, *args, *context)[1]
        return [entry["statement"] for entry in data["matches"]]

    def test_capture_and_retrieve_with_provenance(self):
        checked = {"applicability": "service v3", "verified_at": "2026-01-02T00:00Z"}
        entry   = self.add(claim(**checked))
        self.assertEqual((entry["revision"], entry["state"]), (1, "active"))
        self.assertNotIn("task_id", entry)
        code, data = self.run_cli("get", entry["id"], *PROJECT)
        self.assertEqual((code, data["entry"]), (0, entry))

    def test_tokens_match_whole_words(self):
        self.add(claim("Retry the job, then wait."))
        self.add(claim("All jobs are listed."))
        self.assertEqual(self.search("JOB"), ["Retry the job, then wait."])
        self.assertEqual(self.run_cli("search", "?!", *PROJECT)[0], 1)

    def test_rank_by_distinct_tokens_then_recency(self):
        self.add(claim("import status endpoint"))
        self.add(claim("import once"))
        self.add(claim("import twice"))
        self.assertEqual(
            self.search("import status"),
            ["import status endpoint", "import twice", "import once"],
        )
        self.assertEqual(len(self.search("import", "--limit", "1")), 1)

    def test_scopes_do_not_leak(self):
        entry = self.add(task_claim("import finished"), TASK)
        other = ("--project", "P", "--task", "U")
        for context in (PROJECT, other, ("--project", "Q", "--task", "T"), ()):
            self.assertEqual(self.search("import", context=context), [])
            self.assertEqual(self.run_cli("get", entry["id"], *context)[0], 1)
            self.assertEqual(
                self.run_cli("archive", entry["id"], 1, "x", *context)[0], 1,
            )
        self.assertEqual(len(self.search("import", context=TASK)), 1)

    def test_project_has_entries(self):
        shared = {"statement": "g", "scope": "global", "confidence": "supported",
                  "source_refs": ["s"]}
        self.add(shared, ())
        _, data = self.run_cli("search", "zzz", *PROJECT)
        self.assertEqual(data, {"matches": [], "project_has_entries": False})
        entry = self.add(claim())
        self.run_cli("archive", entry["id"], 1, "old", *PROJECT)
        _, data = self.run_cli("search", "zzz", *PROJECT)
        self.assertTrue(data["project_has_entries"])
        self.assertNotIn("project_has_entries", self.run_cli("search", "g")[1])

    def test_duplicate_add_returns_the_existing_entry(self):
        first = self.add(claim("Use  the API"))
        again = self.add(claim("use the api", source_refs=["other"]))
        self.assertEqual(first, again)
        other = self.add(claim("use the api", applicability="v2"))
        self.assertNotEqual(first["id"], other["id"])

    def test_list_reports_truncation_within_its_filters(self):
        for number in range(3):
            self.add(task_claim(f"note {number}"), TASK)
        self.add(task_claim("maybe", confidence="provisional"), TASK)
        self.add(claim())
        for limit, cut in ((2, True), (3, False)):
            _, data = self.run_cli("list", "--scope", "task", "--limit", limit, *TASK)
            self.assertEqual((len(data["entries"]), data["truncated"]), (limit, cut))
        _, data = self.run_cli(
            "list", "--scope", "task", "--state", "provisional", *TASK,
        )
        self.assertEqual([e["statement"] for e in data["entries"]], ["maybe"])

    def test_confidence_moves_visibility(self):
        entry = self.add(claim("maybe so", confidence="provisional"))
        self.assertEqual(self.search("maybe"), [])
        self.assertEqual(len(self.search("maybe", "--include-provisional")), 1)
        self.assertEqual(self.run_cli("get", entry["id"], *PROJECT)[0], 1)
        path = self.write(claim("maybe so"))
        _, data = self.run_cli("set", entry["id"], 1, path, *PROJECT)
        entry = data["entry"]
        self.assertEqual((entry["state"], entry["revision"]), ("active", 2))
        path = self.write(claim("maybe so", confidence="provisional"))
        self.run_cli("set", entry["id"], 2, path, *PROJECT)
        self.assertEqual(self.search("maybe"), [])

    def test_set_conflicts(self):
        first  = self.add(claim("first", verified_at="2026-01-02T00:00:00Z"))
        second = self.add(claim("second"))
        path   = self.write(claim("second"))
        code, data = self.run_cli("set", first["id"], 1, path, *PROJECT)
        self.assertEqual((code, data["id"]), (3, second["id"]))
        path = self.write(claim("first, revised"))
        _, data = self.run_cli("set", first["id"], 1, path, *PROJECT)
        self.assertEqual(data["entry"]["verified_at"], "2026-01-02T00:00:00Z")
        self.assertEqual(self.run_cli("set", first["id"], 1, path, *PROJECT)[0], 3)
        path = self.write(task_claim("first"))
        self.assertEqual(self.run_cli("set", first["id"], 2, path, *TASK)[0], 1)

    def test_archive_hides_and_is_final(self):
        entry = self.add(claim())
        self.assertEqual(self.run_cli("archive", entry["id"], 2, "x", *PROJECT)[0], 3)
        _, data = self.run_cli("archive", entry["id"], 1, "replaced", *PROJECT)
        self.assertEqual(data["entry"]["reason"], "replaced")
        self.assertEqual(self.run_cli("get", entry["id"], *PROJECT)[0], 1)
        self.assertEqual(self.run_cli("get", entry["id"], "--history", *PROJECT)[0], 0)
        path = self.write(claim())
        self.assertEqual(self.run_cli("set", entry["id"], 2, path, *PROJECT)[0], 3)
        self.assertNotEqual(self.add(claim())["id"], entry["id"])

    def test_bad_candidates_never_create_a_store(self):
        bad = (
            [],
            claim(scope="team"),
            claim(source_refs=[]),
            claim(confidence="sure"),
            claim(task_id="T"),
            claim(project_id="Q"),
            claim(verified_at="2026-01-02T00:00:00+02:00"),
            claim(verified_at="yesterday"),
            claim(" "),
        )
        for candidate in bad:
            path = self.write(candidate)
            self.assertEqual(self.run_cli("add", path, *PROJECT)[0], 1, candidate)
        self.assertFalse(self.db.exists())

    def test_store_selection_and_availability(self):
        self.assertEqual(self.run_cli("search", "x")[0], 2)
        self.assertEqual(self.run_cli("--task", "T", "search", "x")[0], 2)
        self.assertEqual(self.run_cli("list", "--scope", "project")[0], 2)
        self.add(claim())
        absent = self.folder / "no.db"
        self.assertEqual(self.run_cli("--db", absent, "search", "x")[0], 2)
        with mock.patch.dict(os.environ):
            del os.environ["BETTER_MEMORY_DB"]
            self.assertEqual(self.run_cli("search", "x")[0], 2)
            self.assertEqual(self.run_cli("search", "status", "--db", self.db)[0], 0)
        with closing(sqlite3.connect(self.db)) as store:
            store.execute("PRAGMA user_version = 2")
        self.assertEqual(self.run_cli("search", "x")[0], 2)
        self.assertEqual(self.run_cli("add", self.write(claim()), *PROJECT)[0], 2)

    def test_interrupted_and_busy_writes(self):
        entry = self.add(claim())
        path  = self.write(claim("changed"))
        with mock.patch.object(memory.Memory, "fetch", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                memory.main(["set", entry["id"], "1", str(path), *PROJECT])
        self.assertEqual(self.run_cli("get", entry["id"], *PROJECT)[1]["entry"], entry)
        connect = sqlite3.connect
        with closing(connect(self.db, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            with mock.patch.object(
                memory.sqlite3, "connect",
                lambda *args, **options: connect(*args, timeout=0, **options),
            ):
                code, _ = self.run_cli("set", entry["id"], 1, path, *PROJECT)
        self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()
