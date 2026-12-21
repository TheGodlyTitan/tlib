#!/usr/bin/env python3
"""Read or atomically save one recovery checkpoint.

Usage:
    python checkpoint.py read PATH
    python checkpoint.py save PATH INPUT

Prints JSON with ``status``, ``checkpoint`` and ``error``. Exits 0 (``ok``),
1 (``invalid``: absent checkpoint or bad content), 2 (``unavailable``: the
storage or input cannot be used), or 3 (``conflict``: the save would change
the identity of an existing checkpoint).
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterable
from pathlib import Path
import argparse
import json
import os
import sys
import tempfile


CODES    = {"ok": 0, "invalid": 1, "unavailable": 2, "conflict": 3}
OUTCOMES = ("unknown", "applied", "unapplied")
IDENTITY = ("project_id", "task_id")

REQUIRED = {
    "schema_version":   "version",
    "project_id":       "text",
    "task_id":          "text",
    "requirement_refs": "texts",
    "operations":       "rows",
    "resume_note":      "note",
}
OPTIONAL = {
    "run_ref":           "text",
    "plan_ref":          "text",
    "verification_refs": "texts",
    "artifact_refs":     "texts",
}
OPERATION = {
    "id":          "text",
    "description": "text",
    "target":      "text",
    "status":      "text",
}
OPERATION_OPTIONS = {
    "query_ref":        "text",
    "idempotency_ref":  "text",
    "prior_attempt_id": "text",
    "evidence_ref":     "text",
    "disposition_ref":  "text",
}
KINDS = {
    "version": "1",
    "text":    "a nonempty string",
    "texts":   "an array of nonempty strings",
    "rows":    "an array",
    "note":    "a nonempty string or null",
}


class CheckpointError(Exception):
    """A failure with the status the caller should see."""

    def __init__(self, status: str, message: str) -> None:
        super().__init__(message)
        self.status = status


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        sys.exit(emit("unavailable", None, message))


def emit(status: str, checkpoint: dict[str, Any] | None, error: str | None) -> int:
    """Print the report and return its exit code."""
    report = {"status": status, "checkpoint": checkpoint, "error": error}
    print(json.dumps(report, indent=2))
    return CODES[status]


def matches(value: Any, kind: str) -> bool:
    """Return whether a value has the declared kind."""
    if kind == "version":
        return type(value) is int and value == 1
    if kind == "rows":
        return isinstance(value, list)
    if kind == "texts":
        return isinstance(value, list) and all(matches(v, "text") for v in value)
    if kind == "note" and value is None:
        return True
    return isinstance(value, str) and bool(value.strip())


def one_of(options: Iterable[str]) -> str:
    """Return the rule that names every allowed value."""
    return "must be one of " + ", ".join(options)


def check_fields(
    row:      Any,
    path:     str,
    required: dict[str, str],
    optional: dict[str, str],
) -> list[str]:
    """Return what is wrong with a row's field names and kinds."""
    if not isinstance(row, dict):
        return [f"{path} must be an object"]
    known = required | optional
    wrong = [f"{path}.{name} is required" for name in required if name not in row]
    for name, value in row.items():
        if name not in known:
            wrong.append(f"{path}.{name} is not a known field")
        elif not matches(value, known[name]):
            wrong.append(f"{path}.{name} must be {KINDS[known[name]]}")
    return wrong


def validate(data: Any) -> list[str]:
    """Return every reason the checkpoint cannot be trusted."""
    wrong = check_fields(data, "checkpoint", REQUIRED, OPTIONAL)
    if wrong:
        return wrong
    seen: set[str] = set()
    for index, row in enumerate(data["operations"]):
        path  = f"operations[{index}]"
        found = check_fields(row, path, OPERATION, OPERATION_OPTIONS)
        wrong += found
        if found:
            continue
        name   = row["id"]
        status = row["status"]
        prior  = row.get("prior_attempt_id")
        if name in seen:
            wrong.append(f"{path}.id repeats {name!r}")
        if prior is not None and prior not in seen:
            wrong.append(f"{path}.prior_attempt_id names no earlier operation")
        if status not in OUTCOMES:
            wrong.append(f"{path}.status {one_of(OUTCOMES)}")
        if status in ("applied", "unapplied") and "evidence_ref" not in row:
            wrong.append(f"{path}.evidence_ref is required when {status}")
        closing = data["resume_note"] is None
        if closing and status == "unknown" and "disposition_ref" not in row:
            wrong.append(f"{path} is unknown, so closing needs its disposition_ref")
        seen.add(name)
    return wrong


def load(path: Path) -> dict[str, Any]:
    """Return the valid checkpoint held in a file.

    Raises
    ------
    `FileNotFoundError`
        If the file does not exist.
    `CheckpointError`
        If the file cannot be read or its content is invalid.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise
    except OSError as error:
        raise CheckpointError("unavailable", f"cannot read {path}: {error}") from error
    except ValueError as error:
        raise CheckpointError("invalid", f"not valid JSON: {error}") from error
    if wrong := validate(data):
        raise CheckpointError("invalid", "; ".join(wrong))
    return data


def read(path: Path) -> dict[str, Any]:
    """Return the stored checkpoint, or raise `CheckpointError`."""
    try:
        return load(path)
    except FileNotFoundError as error:
        if path.parent.is_dir():
            raise CheckpointError("invalid", f"no checkpoint at {path}") from error
        raise CheckpointError("unavailable", f"no directory {path.parent}") from error


def replace(path: Path, text: str) -> None:
    """Write a flushed temporary file, then move it over the target."""
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def save(path: Path, source: Path) -> dict[str, Any]:
    """Return the checkpoint as read back, or raise `CheckpointError`."""
    try:
        data = load(source)
    except FileNotFoundError as error:
        raise CheckpointError("unavailable", f"no input at {source}") from error
    try:
        current = load(path)
    except FileNotFoundError:
        current = data
    if any(current[name] != data[name] for name in IDENTITY):
        raise CheckpointError("conflict", f"{path} belongs to another project or task")
    try:
        replace(path, json.dumps(data, indent=2) + "\n")
    except OSError as error:
        raise CheckpointError("unavailable", f"cannot save {path}: {error}") from error
    return read(path)


def main(argv: list[str] | None = None) -> int:
    parser   = JsonParser(description="Read or save a recovery checkpoint.")
    commands = parser.add_subparsers(dest="command", required=True)
    reading  = commands.add_parser("read")
    saving   = commands.add_parser("save")
    for command in (reading, saving):
        command.add_argument("path", type=Path)
    saving.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    path = args.path.resolve()
    try:
        data = read(path) if args.command == "read" else save(path, args.input)
    except CheckpointError as error:
        return emit(error.status, None, str(error))
    return emit("ok", data, None)


if __name__ == "__main__":
    sys.exit(main())
