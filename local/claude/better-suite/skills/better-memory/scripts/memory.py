#!/usr/bin/env python3
"""Store and retrieve scoped knowledge entries in a private SQLite file.

Usage:
    python memory.py [--db PATH] [--project ID [--task ID]] COMMAND ...

    add CANDIDATE
    search QUERY [--limit N] [--include-provisional]
    list --scope SCOPE [--limit N] [--state STATE]
    get ID [--include-provisional] [--history]
    set ID EXPECTED_REVISION CANDIDATE
    archive ID EXPECTED_REVISION REASON

``--db`` overrides the ``BETTER_MEMORY_DB`` environment variable. Prints JSON
with ``status``, ``data`` and ``error``. Exits 0 (``ok``), 1 (``invalid``),
2 (``unavailable``) or 3 (``conflict``).
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from uuid import uuid4
import argparse
import datetime
import json
import os
import re
import sqlite3
import sys
import unicodedata


CODES   = {"ok": 0, "invalid": 1, "unavailable": 2, "conflict": 3}
SCOPES  = {"global": (), "project": ("project_id",), "task": ("project_id", "task_id")}
STATES  = {"supported": "active", "provisional": "provisional"}
VERSION = 1

SCHEMA = """
CREATE TABLE entries (
    id            TEXT PRIMARY KEY,
    revision      INTEGER NOT NULL,
    statement     TEXT NOT NULL,
    normalized    TEXT NOT NULL,
    scope         TEXT NOT NULL,
    project_id    TEXT,
    task_id       TEXT,
    confidence    TEXT NOT NULL,
    source_refs   TEXT NOT NULL,
    applicability TEXT,
    verified_at   TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    state         TEXT NOT NULL,
    reason        TEXT
)
"""

IN_SCOPE = """(
    scope = 'global'
    OR (scope = 'project' AND project_id = :project)
    OR (scope = 'task' AND project_id = :project AND task_id = :task)
)"""


class MemoryStoreError(Exception):
    """A failure with the status the caller should see.

    Attributes
    ----------
    data : `dict[str, Any]` | `None`
        Identifies the entry that caused a conflict.
    """

    def __init__(
        self,
        status:  str,
        message: str,
        data:    dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.data   = data


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        sys.exit(emit("unavailable", None, message))


def emit(status: str, data: dict[str, Any] | None, error: str | None) -> int:
    """Print the report and return its exit code."""
    print(json.dumps({"status": status, "data": data, "error": error}, indent=2))
    return CODES[status]


def is_text(value: Any) -> bool:
    """Return whether a value is a nonempty string."""
    return isinstance(value, str) and bool(value.strip())


def one_of(options: Iterable[str]) -> str:
    """Return the rule that names every allowed value."""
    return "must be one of " + ", ".join(options)


def normalize(statement: str) -> str:
    """Return a statement with case and whitespace folded."""
    return " ".join(statement.casefold().split())


def tokenize(text: str) -> set[str]:
    """Return the case-folded alphanumeric tokens of a text."""
    folded = unicodedata.normalize("NFC", text).casefold()
    return set(re.findall(r"[^\W_]+", folded))


def read_clock() -> str:
    """Return the current UTC time, which sorts as text."""
    now = datetime.datetime.now(datetime.UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def is_utc(value: Any) -> bool:
    """Return whether a value is an ISO 8601 timestamp in UTC."""
    try:
        offset = datetime.datetime.fromisoformat(value).utcoffset()
    except (TypeError, ValueError):
        return False
    return offset == datetime.timedelta()


def load_candidate(path: Path, context: dict[str, str | None]) -> dict[str, Any]:
    """Return a valid candidate whose scope keys match the context.

    Raises
    ------
    `MemoryStoreError`
        If the file cannot be read or its content is not a valid candidate.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise MemoryStoreError("unavailable", f"cannot read {path}: {error}") from error
    except ValueError as error:
        raise MemoryStoreError("invalid", f"not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise MemoryStoreError("invalid", "candidate must be an object")
    scope = data.get("scope")
    if not isinstance(scope, str) or scope not in SCOPES:
        raise MemoryStoreError("invalid", f"scope {one_of(SCOPES)}")
    required = ("statement", "scope", "confidence", "source_refs", *SCOPES[scope])
    known    = (*required, "applicability", "verified_at")
    wrong    = [f"{name} is required" for name in required if name not in data]
    wrong   += [f"{name} is not a field of a {scope} candidate"
                for name in data if name not in known]
    for name in ("statement", "applicability", *SCOPES[scope]):
        if name in data and not is_text(data[name]):
            wrong.append(f"{name} must be a nonempty string")
    if data.get("confidence") not in ("supported", "provisional"):
        wrong.append("confidence must be supported or provisional")
    sources = data.get("source_refs")
    if not isinstance(sources, list) or not sources or not all(map(is_text, sources)):
        wrong.append("source_refs must be a nonempty array of nonempty strings")
    if "verified_at" in data and not is_utc(data["verified_at"]):
        wrong.append("verified_at must be a UTC timestamp")
    for name in SCOPES[scope]:
        if data.get(name) != context[name]:
            wrong.append(f"{name} does not match the command's context")
    if wrong:
        raise MemoryStoreError("invalid", "; ".join(wrong))
    return data


def connect(path: Path, writing: bool, creating: bool = False) -> sqlite3.Connection:
    """Open the store, checking its schema version.

    Parameters
    ----------
    creating : `bool`
        Create a missing store with owner-only permissions.

    Raises
    ------
    `MemoryStoreError`
        If the store is missing or its schema version is not supported.
    """
    path = path.resolve()
    if not path.is_file():
        if not creating:
            raise MemoryStoreError("unavailable", f"no store at {path}")
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
    mode  = "rw" if writing else "ro"
    name  = f"{path.as_uri()}?mode={mode}"
    store = sqlite3.connect(name, uri=True, isolation_level=None)
    try:
        store.row_factory = sqlite3.Row
        if writing:
            store.execute("BEGIN IMMEDIATE")
        version = store.execute("PRAGMA user_version").fetchone()[0]
        tables  = store.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]
        if creating and version == 0 and tables == 0:
            store.execute(SCHEMA)
            store.execute(f"PRAGMA user_version = {VERSION}")
        elif version != VERSION:
            raise MemoryStoreError("unavailable", f"unsupported schema {version}")
    except BaseException:
        store.close()
        raise
    return store


def export(row: sqlite3.Row) -> dict[str, Any]:
    """Return an entry in the shared format, without its unset fields."""
    entry = {name: row[name] for name in row.keys() if name != "normalized"}
    entry["source_refs"] = json.loads(entry["source_refs"])
    return {name: value for name, value in entry.items() if value is not None}


class Memory:
    """Run one command against an open store."""

    def __init__(
        self,
        store:   sqlite3.Connection,
        context: dict[str, str | None],
    ) -> None:
        self.store = store
        self.scope = {"project": context["project_id"], "task": context["task_id"]}

    def select(self, where: str, **values: Any) -> list[sqlite3.Row]:
        """Return the in-scope rows that match, newest update first."""
        return self.store.execute(
            f"SELECT * FROM entries WHERE {IN_SCOPE} AND {where} "
            "ORDER BY updated_at DESC, id",
            self.scope | values,
        ).fetchall()

    def find_duplicate(
        self,
        candidate: dict[str, Any],
        besides:   str = "",
    ) -> sqlite3.Row | None:
        """Return another unarchived entry that makes the same claim."""
        rows = self.select(
            "state != 'archived' AND id != :besides AND scope = :scope "
            "AND normalized = :normalized AND applicability IS :applicability",
            besides       = besides,
            scope         = candidate["scope"],
            normalized    = normalize(candidate["statement"]),
            applicability = candidate.get("applicability"),
        )
        return rows[0] if rows else None

    def add(self, candidate: dict[str, Any]) -> dict[str, Any]:
        """Insert a candidate, or return the entry that already says it."""
        if duplicate := self.find_duplicate(candidate):
            return {"created": False, "entry": export(duplicate)}
        now   = read_clock()
        entry = {
            "id":            str(uuid4()),
            "revision":      1,
            "statement":     candidate["statement"],
            "normalized":    normalize(candidate["statement"]),
            "scope":         candidate["scope"],
            "project_id":    candidate.get("project_id"),
            "task_id":       candidate.get("task_id"),
            "confidence":    candidate["confidence"],
            "source_refs":   json.dumps(candidate["source_refs"]),
            "applicability": candidate.get("applicability"),
            "verified_at":   candidate.get("verified_at"),
            "created_at":    now,
            "updated_at":    now,
            "state":         STATES[candidate["confidence"]],
        }
        names = ", ".join(entry)
        marks = ", ".join(f":{name}" for name in entry)
        self.store.execute(f"INSERT INTO entries ({names}) VALUES ({marks})", entry)
        return {"created": True, "entry": self.fetch(entry["id"])}

    def fetch(self, identity: str) -> dict[str, Any]:
        """Return one in-scope entry in any state."""
        return export(self.select("id = :id", id=identity)[0])

    def search(self, query: str, limit: int, provisional: bool) -> dict[str, Any]:
        """Return entries ranked by how many query tokens they hold."""
        wanted = tokenize(query)
        if not wanted:
            raise MemoryStoreError("invalid", "the query has no searchable token")
        # ponytail: scans every in-scope row, add FTS5 if a store gets slow
        ranked = []
        states = "(state = 'active' OR (:all AND state = 'provisional'))"
        for row in self.select(states, all=provisional):
            held = tokenize(row["statement"]) | tokenize(row["applicability"] or "")
            if score := len(wanted & held):
                ranked.append((score, row))
        ranked.sort(key=lambda pair: -pair[0])
        data: dict[str, Any] = {"matches": [export(row) for _, row in ranked[:limit]]}
        if self.scope["project"]:
            data["project_has_entries"] = bool(self.select("scope != 'global'"))
        return data

    def enumerate(self, scope: str, limit: int, state: str) -> dict[str, Any]:
        """Return one scope's entries and whether the limit cut any off."""
        rows = self.select("scope = :name AND state = :state", name=scope, state=state)
        return {
            "entries":   [export(row) for row in rows[:limit]],
            "truncated": len(rows) > limit,
        }

    def get(self, identity: str, provisional: bool, history: bool) -> dict[str, Any]:
        """Return one entry, treating a hidden one as missing."""
        rows    = self.select("id = :id", id=identity)
        visible = {"active"}
        if provisional:
            visible.add("provisional")
        if history:
            visible.add("archived")
        if not rows or rows[0]["state"] not in visible:
            raise MemoryStoreError("invalid", "no visible entry has that ID")
        return {"entry": export(rows[0])}

    def claim(self, identity: str, revision: int) -> sqlite3.Row:
        """Return an unarchived entry at the revision the caller expects.

        Raises
        ------
        `MemoryStoreError`
            If the entry is missing, archived, or at another revision.
        """
        rows = self.select("id = :id", id=identity)
        if not rows:
            raise MemoryStoreError("invalid", "no visible entry has that ID")
        row  = rows[0]
        data = {"id": identity, "revision": row["revision"], "state": row["state"]}
        if row["state"] == "archived":
            raise MemoryStoreError("conflict", "the entry is archived", data)
        if row["revision"] != revision:
            raise MemoryStoreError("conflict", "the entry has another revision", data)
        return row

    def set(
        self,
        identity:  str,
        revision:  int,
        candidate: dict[str, Any],
    ) -> dict[str, Any]:
        """Replace an entry's content, keeping an omitted ``verified_at``."""
        row = self.claim(identity, revision)
        if candidate["scope"] != row["scope"]:
            raise MemoryStoreError("invalid", "another scope needs a new entry")
        if duplicate := self.find_duplicate(candidate, identity):
            data = {"id": duplicate["id"], "state": duplicate["state"]}
            raise MemoryStoreError("conflict", "another entry makes this claim", data)
        self.update(
            row,
            statement     = candidate["statement"],
            normalized    = normalize(candidate["statement"]),
            confidence    = candidate["confidence"],
            source_refs   = json.dumps(candidate["source_refs"]),
            applicability = candidate.get("applicability"),
            verified_at   = candidate.get("verified_at", row["verified_at"]),
            state         = STATES[candidate["confidence"]],
        )
        return {"entry": self.fetch(identity)}

    def archive(self, identity: str, revision: int, reason: str) -> dict[str, Any]:
        """Hide an entry from default retrieval and record why."""
        if not reason.strip():
            raise MemoryStoreError("invalid", "archiving needs a reason")
        self.update(self.claim(identity, revision), state="archived", reason=reason)
        return {"entry": self.fetch(identity)}

    def update(self, row: sqlite3.Row, **values: Any) -> None:
        """Write new column values under the next revision."""
        values |= {"revision": row["revision"] + 1, "updated_at": read_clock()}
        pairs   = ", ".join(f"{name} = :{name}" for name in values)
        self.store.execute(
            f"UPDATE entries SET {pairs} WHERE id = :id", values | {"id": row["id"]},
        )


def parse_count(text: str) -> int:
    """Return a positive integer argument."""
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def build_parser() -> JsonParser:
    """Return a parser that takes the context on either side of the command."""
    context = argparse.ArgumentParser(add_help=False)
    for name, kind in (("--db", Path), ("--project", str), ("--task", str)):
        context.add_argument(name, type=kind, default=argparse.SUPPRESS)
    parser   = JsonParser(description="Scoped knowledge entries.", parents=[context])
    commands = parser.add_subparsers(dest="command", required=True)
    build    = {
        name: commands.add_parser(name, parents=[context])
        for name in ("add", "search", "list", "get", "set", "archive")
    }
    build["search"].add_argument("query")
    build["list"].add_argument("--scope", required=True, choices=SCOPES)
    build["list"].add_argument(
        "--state", default="active", choices=("active", "provisional", "archived"),
    )
    for name in ("search", "list"):
        build[name].add_argument("--limit", type=parse_count, default=20)
    for name in ("get", "set", "archive"):
        build[name].add_argument("id")
    for name in ("set", "archive"):
        build[name].add_argument("revision", type=parse_count)
    for name in ("search", "get"):
        build[name].add_argument("--include-provisional", action="store_true")
    build["get"].add_argument("--history", action="store_true")
    for name in ("add", "set"):
        build[name].add_argument("candidate", type=Path)
    build["archive"].add_argument("reason")
    return parser


def run(args: argparse.Namespace, parser: JsonParser) -> dict[str, Any]:
    """Run the parsed command and return its data."""
    context = {
        "project_id": getattr(args, "project", None),
        "task_id":    getattr(args, "task", None),
    }
    path = getattr(args, "db", None) or os.environ.get("BETTER_MEMORY_DB")
    if not path:
        parser.error("set BETTER_MEMORY_DB or pass --db")
    if any(value is not None and not is_text(value) for value in context.values()):
        parser.error("--project and --task cannot be empty")
    if context["task_id"] and not context["project_id"]:
        parser.error("--task requires --project")
    if args.command == "list":
        for name in SCOPES[args.scope]:
            if not context[name]:
                parser.error(f"--scope {args.scope} requires {name}")
    candidate: dict[str, Any] = {}
    if args.command in ("add", "set"):
        candidate = load_candidate(args.candidate, context)
    writing  = args.command in ("add", "set", "archive")
    creating = args.command == "add"
    with closing(connect(Path(path), writing, creating)) as store:
        memory = Memory(store, context)
        match args.command:
            case "add":
                data = memory.add(candidate)
            case "search":
                data = memory.search(args.query, args.limit, args.include_provisional)
            case "list":
                data = memory.enumerate(args.scope, args.limit, args.state)
            case "get":
                data = memory.get(args.id, args.include_provisional, args.history)
            case "set":
                data = memory.set(args.id, args.revision, candidate)
            case _:
                data = memory.archive(args.id, args.revision, args.reason)
        if writing:
            store.execute("COMMIT")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args   = parser.parse_args(argv)
    try:
        return emit("ok", run(args, parser), None)
    except MemoryStoreError as error:
        return emit(error.status, error.data, str(error))
    except sqlite3.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 0xFF
        busy = code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
        return emit("conflict" if busy else "unavailable", None, str(error))
    except OSError as error:
        return emit("unavailable", None, str(error))


if __name__ == "__main__":
    sys.exit(main())
