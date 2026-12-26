#!/usr/bin/env python3
"""Capture and compare Scrydex JSON schemas offline in the same venv.

    python -I check_schemas.py capture src before.json
    python -I check_schemas.py compare before.json after.json --approve ok.json

Capture imports every SDK module. Use only trusted checkouts. Compare
prints outstanding changes as JSON lines. Approve individual schema
descriptions by putting reviewed records in a JSON array. Paths start
with the qualified model name and mode. Array indices are integers.
For descriptions, null means absent. Never approve a whole diff blindly.
"""

import argparse
import importlib
import json
import sys
from pathlib import Path

MODES = ("validation", "serialization")


def capture(src):
    """Include game specializations created while importing the SDK."""
    from pydantic import BaseModel

    package = src.resolve() / "scrydex"
    init = package / "__init__.py"
    if not init.is_file():
        raise ValueError(f"missing {init}")
    sys.path.insert(0, str(package.parent))
    if Path(importlib.import_module("scrydex").__file__).resolve() != init:
        raise ValueError("wrong scrydex checkout loaded")

    models = set()
    for file in sorted(package.rglob("*.py")):
        parts = file.relative_to(package.parent).with_suffix("").parts
        name = ".".join(parts).removesuffix(".__init__")
        module = importlib.import_module(name)
        for obj in vars(module).values():
            if (isinstance(obj, type) and obj.__module__ == name
                    and issubclass(obj, BaseModel)
                    and not obj.__pydantic_generic_metadata__["origin"]):
                models.add(obj)

    from scrydex.models.shared import SharedModel

    # Each scoped class shares its name with a Pydantic intermediary.
    models.update(SharedModel._SCOPED.values())
    result = {}
    for model in sorted(models, key=str):
        key = f"{model.__module__}.{model.__qualname__}"
        if key in result:
            raise ValueError(f"duplicate model {key}")
        result[key] = {m: model.model_json_schema(mode=m) for m in MODES}
    validate(result)
    return result


def validate(snapshot):
    if not isinstance(snapshot, dict) or not snapshot:
        raise ValueError("expected a nonempty model mapping")
    for name, modes in snapshot.items():
        if (not isinstance(modes, dict) or set(modes) != set(MODES)
                or not all(isinstance(s, dict) for s in modes.values())):
            raise ValueError(f"invalid schema modes for {name}")


def description(path):
    """Recognize annotation positions, excluding arbitrary JSON data."""
    if len(path) < 3 or path[-1] != "description":
        return False
    steps = iter(path[2:-1])
    for key in steps:
        if key in ("properties", "$defs", "patternProperties", "dependentSchemas"):
            if not isinstance(next(steps, None), str):
                return False
        elif key in ("anyOf", "allOf", "oneOf", "prefixItems"):
            if type(next(steps, None)) is not int:
                return False
        elif key not in ("items", "additionalProperties", "contains", "not",
                         "propertyNames", "if", "then", "else", "unevaluatedItems",
                         "unevaluatedProperties", "contentSchema"):
            return False
    return True


MISSING = object()


def changes(old, new, path=()):
    """Treat arrays as ordered and distinguish booleans from numbers."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            yield from changes(old.get(key, MISSING), new.get(key, MISSING), path + (key,))
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        for i, pair in enumerate(zip(old, new)):
            yield from changes(*pair, path + (i,))
    elif type(old) is not type(new) or repr(old) != repr(new):
        yield path, old, new


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def compare(before, after, approvals):
    validate(before)
    validate(after)
    if not isinstance(approvals, list):
        raise ValueError("expected a JSON array of approvals")
    pending = {encode(record) for record in approvals}
    if len(pending) != len(approvals):
        raise ValueError("duplicate approval")
    count = 0
    for path, old, new in changes(before, after):
        record = encode(dict(path=path, before=None if old is MISSING else old,
                             after=None if new is MISSING else new))
        if (record in pending and description(path)
                and all(v is MISSING or isinstance(v, str) for v in (old, new))):
            pending.remove(record)
        else:
            print(record)
            count += 1
    if pending:
        raise ValueError(f"stale or invalid approval: {min(pending)}")
    if count:
        raise ValueError(f"{count} unapproved changes")


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    encode(data)  # Reject nonfinite numbers even in otherwise identical inputs.
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("capture")
    save.add_argument("src", type=Path)
    save.add_argument("output", type=Path)
    check = commands.add_parser("compare")
    check.add_argument("before", type=Path)
    check.add_argument("after", type=Path)
    check.add_argument("--approve", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "capture":
            snapshot = capture(args.src)
            args.output.write_bytes(encode(snapshot).encode("ascii") + b"\n")
            print(f"{len(snapshot)} models, both modes")
        else:
            approvals = load(args.approve) if args.approve else []
            compare(load(args.before), load(args.after), approvals)
            print(f"matched with {len(approvals)} approved descriptions")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
