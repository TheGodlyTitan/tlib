#!/usr/bin/env python3
"""Exercise schema approval boundaries with python -I test_check_schemas.py."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_schemas import compare, unique


def snapshot(schema):
    return {"M": {"validation": schema, "serialization": {}}}


def approval(*path, before="old", after="new"):
    return dict(path=["M", "validation", *path], before=before, after=after)


class SchemaTests(unittest.TestCase):
    def reject(self, old, new, records):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            compare(old, new, records)

    def test_exact(self):
        old = snapshot({"description": "old"})
        new = snapshot({"description": "new"})
        record = approval("description")
        compare(old, old, [])
        compare(old, new, [record])
        compare(snapshot({}), new, [approval("description", before=None)])
        compare(old, snapshot({}), [approval("description", after=None)])
        self.reject(old, new, [])
        self.reject(old, old, [record])
        self.reject(old, new, [record, record])
        self.reject(old, new, [approval("description", before="wrong")])
        self.reject(old, new, [approval("description", after="wrong")])
        self.reject(old, new, [approval("items", "description")])
        self.reject(snapshot({"description": None}), new,
                    [approval("description", before=None)])

    def test_nested(self):
        def nested(value):
            return snapshot({"$defs": {"A": {"anyOf": [{"description": value}]}}})

        record = approval("$defs", "A", "anyOf", 0, "description")
        compare(nested("old"), nested("new"), [record])

    def test_data_and_property_names(self):
        for key in ("properties", "$defs", "default", "examples", "const", "x-data"):
            old = snapshot({key: {"description": "old"}})
            new = snapshot({key: {"description": "new"}})
            self.reject(old, new, [approval(key, "description")])
        self.reject(snapshot({"type": "old"}), snapshot({"type": "new"}),
                    [approval("type")])

    def test_structure(self):
        one = snapshot({})
        self.reject(dict(one, N=one["M"]), one, [])
        self.reject(one, {"M": {"validation": {}}}, [])
        self.reject({}, {}, [])
        self.reject(snapshot({"const": True}), snapshot({"const": 1}), [])
        self.reject(snapshot({"enum": [1, 2]}), snapshot({"enum": [2, 1]}), [])
        with self.assertRaises(ValueError):
            unique([("M", {}), ("M", {})])


if __name__ == "__main__":
    unittest.main()
