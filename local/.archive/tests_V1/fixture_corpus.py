"""Reading the fixture corpus. The reader half of the layout.

``docs/reference/testing.md`` "The corpus" is the specification, and
``scripts/corpus.py`` is the writer: it is what capture runs write through,
what ``promote`` seeds from, and what regenerates ``index.json``.

This is the half the suite needs, and it is here rather than imported from
there because ``scripts/`` is not in the repository — ``.gitignore``
excludes it along with ``docs/`` — so a clone has the corpus and the tests
and neither of the two scripts that produced them. A suite that imported
one would not collect in CI. See Open Question 27.

Nothing here writes. An entry on disk is what was paid for.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from scrydex_v1.cache.manager import cache_key

FIXTURES = Path(__file__).resolve().parent / "fixtures"
RESPONSES = FIXTURES / "responses"
INVALID = FIXTURES / "invalid"

__all__ = (
    "FIXTURES",
    "INVALID",
    "RESPONSES",
    "comparable",
    "entries",
    "entry_cache_key",
    "entry_payload",
    "read",
    "records",
)


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def entries(domain: str | None = None) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Every entry, or every entry of one domain, in a stable order."""
    base = RESPONSES / domain if domain else RESPONSES
    for path in sorted(base.rglob("*.json")):
        yield path, read(path)


def records(domain: str | None = None) -> Iterator[Any]:
    """The records inside the entries: a page yields each of its own."""
    for _, entry in entries(domain):
        payload = entry.get("payload")
        body = payload.get("data", payload) if isinstance(payload, dict) else payload
        if isinstance(body, list):
            yield from body
        elif body is not None:
            yield body


def relative(path: Path) -> str:
    """An entry's path as ``index.json`` and the canary set name it."""
    return path.relative_to(RESPONSES).as_posix().removesuffix(".json")


def entry_cache_key(entry: dict[str, Any]) -> str | None:
    """The cache key an entry answers to, or ``None`` if it has none.

    A captured page records the key the SDK asked under, so it is read
    rather than reconstructed. The three promoted samples predate the
    corpus and carry no key (Open Question 23), so theirs is derived from
    the endpoint — which is possible exactly when the endpoint is a plain
    record path, and is not for ``cards/{id}/price_history``.

    A recorded key written before the API version became a segment is
    brought forward here rather than by editing 230 committed files: the
    corpus holds what was paid for, and the key is the SDK's own note of
    which request it answered. The rewrite is the same one the database
    migration performs, and it is deterministic for the same reason —
    every key the corpus holds was written by a resource declaring ``v1``.
    """
    recorded = entry.get("cache_key")
    if recorded:
        return _versioned(str(recorded))
    endpoint = str(entry.get("endpoint", ""))
    if "{" in endpoint:
        return None
    domain, version, *tail = endpoint.strip("/").split("/")
    if len(tail) != 2:
        return None
    resource, identifier = tail
    return cache_key(domain, resource, identifier, version=version)


def _versioned(key: str) -> str:
    """``pokemon/cards?…`` as ``pokemon/v1/cards?…``, and anything else as-is."""
    domain, _, tail = key.partition("/")
    first = tail.partition("/")[0].partition("?")[0]
    if len(first) > 1 and first[0] == "v" and first[1:].isdigit():
        return key
    return f"{domain}/v1/{tail}"


def entry_payload(entry: dict[str, Any]) -> Any:
    """What the API sent, which for a promoted sample needs its envelope back.

    ``scripts/corpus.py`` records in the entry itself that a promoted
    sample is the record *without* the ``data`` wrapper the API puts around
    it. Restoring the wrapper here is reading that field, not editing the
    corpus — the payload on disk stays the committed one, and a capture run
    replaces the entry with the real response.
    """
    payload = entry["payload"]
    if entry.get("promoted_from") and "data" not in payload:
        return {"data": payload}
    return payload


def comparable(payload: Any) -> Any:
    """A payload in the shape a drift comparison can read.

    Three things are normalised away before anything is compared, and each
    would otherwise be reported as a change on every single run:

    - ``_cache_metadata``, which is Scrydex reporting its own cache and
      carries a fresh timestamp every time.
    - the ``data`` wrapper on a *record*, because the promoted corpus
      entries are the record without it and a fresh response has it.
    - nothing at all on a *page*: ``data`` is the list there, and the
      envelope around it is exactly what the pagination canaries watch.
    """
    if not isinstance(payload, dict):
        return payload
    body = {key: value for key, value in payload.items() if key != "_cache_metadata"}
    inner = body.get("data")
    return inner if isinstance(inner, dict) else body
