#!/usr/bin/env python3
"""Self-check for check_dispatch.py. Run: python test_check_dispatch.py"""
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import tempfile
import unittest

import check_dispatch


def writer(name, *paths, state="pending", reserved=False, requires=(), resources=()):
    return {
        "id":        name,
        "mode":      "write",
        "requires":  list(requires),
        "state":     state,
        "writes":    list(paths),
        "resources": list(resources),
        "reserved":  reserved,
    }


def reader(name, state="pending", requires=()):
    return {
        "id":        name,
        "mode":      "read",
        "requires":  list(requires),
        "state":     state,
        "writes":    [],
        "resources": [],
    }


def held(name, *paths, state="active", **extra):
    return writer(name, *paths, state=state, reserved=True, **extra)


class CheckDispatch(unittest.TestCase):
    def run_check(self, ready, *rows, **limits):
        data = {"max_parallel": 9, "ready": ready, "assignments": list(rows), **limits}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "assignments.json")
            path.write_text(json.dumps(data), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = check_dispatch.main([str(path)])
        return code, json.loads(out.getvalue())["findings"]

    def expect(self, code, ready, *rows, says="", **limits):
        actual, findings = self.run_check(ready, *rows, **limits)
        self.assertEqual(actual, code, findings)
        self.assertIn(says, json.dumps(findings))

    def test_disjoint_writers_may_start(self):
        self.expect(0, ["a", "b"], writer("a", "src/a.py"), writer("b", "src/ab.py"))

    def test_overlapping_paths_conflict(self):
        for left, right in (
            ("src", "src/a.py"), ("src/A.py", "src/a.py"), (".", "docs/x.md"),
        ):
            self.expect(
                3, ["a", "b"], writer("a", left), writer("b", right), says="overlap",
            )

    def test_shared_resource_conflicts(self):
        self.expect(
            3, ["a"],
            writer("a", "x", resources=["Test-DB"]),
            held("b", "y", resources=["test-db"]),
            says="resource",
        )

    def test_stopped_writer_keeps_its_reservation(self):
        for state in ("submitted", "blocked"):
            self.expect(
                3, ["b"], held("a", "src", state=state), writer("b", "src/x"),
                says="overlap",
            )
            self.expect(
                0, ["b"], writer("a", "src", state=state), writer("b", "src/x"),
            )

    def test_correction_reuses_its_own_reservation(self):
        self.expect(0, ["a"], held("a", "src", state="pending"))
        self.expect(3, ["a"], held("a", "src", state="submitted"), says="not pending")

    def test_parent_takes_no_slot_but_blocks_overlap(self):
        rows = [writer(name, name) for name in "abc"]
        self.expect(
            0, ["a", "b", "c", "r"], held("parent", "docs"), reader("r"), *rows,
            max_writers=3, max_parallel=4,
        )
        self.expect(
            3, ["a"], held("parent", "a/x"), writer("a", "a"), says="overlap",
        )
        self.expect(1, ["parent"], held("parent", "docs"), says="not dispatched")

    def test_limits(self):
        rows = [writer(name, name) for name in "abcd"]
        self.expect(3, list("abcd"), *rows, max_writers=3, says="max_writers")
        self.expect(3, list("abcd"), *rows, max_parallel=3, says="max_parallel")
        busy = reader("r", "active")
        self.expect(3, ["a"], rows[0], busy, max_parallel=1, says="max_parallel")

    def test_prerequisites(self):
        for state, code in (("submitted", 3), ("accepted", 0)):
            self.expect(code, ["b"], reader("a", state), reader("b", requires=["a"]))
        self.expect(1, ["a"], reader("a", requires=["z"]), says="unknown assignment")
        self.expect(
            1, [], reader("a", requires=["b"]), reader("b", requires=["a"]),
            says="cyclic",
        )

    def test_invalid_content(self):
        outside = ("/etc", "C:/x", "a/../b")
        unclear = ("a\\b", "src/*.py", "src/", "./a", "a//b")
        for path in outside + unclear:
            self.expect(1, ["a"], writer("a", path), says="canonical")
        self.expect(1, ["a"], writer("a"), says="must declare")
        loose = writer("a", "x", state="active")
        self.expect(1, [], loose, says="hold its reservation")
        self.expect(1, ["a"], reader("a") | {"writes": ["x"]}, says="read assignment")
        self.expect(1, ["a"], reader("a"), reader("a"), says="repeats")
        self.expect(1, ["a", "a"], reader("a"), says="more than once")
        self.expect(1, ["z"], says="not declared")
        self.expect(1, [], None, says="must be an object")
        self.expect(1, [], max_parallel=True, says="positive integer")

    def test_unreadable_input(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_dispatch.main(["no-such-file.json"]), 2)


if __name__ == "__main__":
    unittest.main()
