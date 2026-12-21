"""The difference table of docs/reference/testing.md "Drift detection".

Drift answers one question — has the API changed since the corpus was
captured? — and the answer is only useful if additions and removals are
told apart:

====================================  ========
A field removed, or its type changed  **Fail**
A new enum value                      Report
A new field                           Report
A new expansion or new cards          Report
Nothing changed                       Pass
====================================  ========

The distinction is the whole design. A removal breaks callers and has to
stop a release; an addition is work to schedule. A drift run that failed on
every addition would be disabled inside a month, and then nobody learns
anything.

The comparison is here rather than in the test because it costs nothing to
run and everything to get wrong: ``tests/unit/test_drift.py`` drives it
against doctored copies of a real corpus entry, so the half of the drift
run that decides what a difference *means* is proven before a credit is
spent on the half that fetches.

It lives in ``tests/`` rather than ``scripts/`` because ``.gitignore``
excludes ``scripts/``: a clone has the corpus and the suite and neither of
the scripts that filled it, so a test importing from there would not
collect in CI. See Open Question 27.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import archive.tests.fixture_corpus as fixture_corpus

__all__ = ("Difference", "Drift", "canaries", "compare")


@dataclass(frozen=True)
class Difference:
    """One difference, at one path, with the two sides that disagree."""

    path: str
    detail: str

    def __str__(self) -> str:
        return f"{self.path}: {self.detail}" if self.path else self.detail


@dataclass
class Drift:
    """What one comparison found, split by what it means.

    ``removed`` and ``retyped`` fail a run; the other three report. Nothing
    in any list means the API has not changed under us.
    """

    removed: list[Difference] = field(default_factory=list)
    retyped: list[Difference] = field(default_factory=list)
    added: list[Difference] = field(default_factory=list)
    values: list[Difference] = field(default_factory=list)
    counts: list[Difference] = field(default_factory=list)

    @property
    def fatal(self) -> list[Difference]:
        """The differences that stop a release. A model is about to break."""
        return [*self.removed, *self.retyped]

    @property
    def reportable(self) -> list[Difference]:
        """The differences that are work to schedule, not failures to fix."""
        return [*self.added, *self.values, *self.counts]

    def __bool__(self) -> bool:
        return bool(self.fatal or self.reportable)

    def report(self) -> str:
        groups = (
            ("FAIL  field removed", self.removed),
            ("FAIL  type changed", self.retyped),
            ("      new field", self.added),
            ("      new value", self.values),
            ("      new records", self.counts),
        )
        lines = [
            f"{label}: {difference}"
            for label, differences in groups
            for difference in differences
        ]
        return "\n".join(lines) or "no change"


def _kind(value: Any) -> str:
    """The type as drift cares about it: shape, not Python's class name.

    ``None`` is its own kind rather than the absence of one, because a
    field that starts arriving as null is a change worth reporting and is
    not a removal. ``int`` and ``float`` are one kind: a price that comes
    back whole is not a type change.
    """
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def compare(old: Any, new: Any, path: str = "", found: Drift | None = None) -> Drift:
    """What changed between a corpus entry's payload and a fresh response.

    Recursive over objects and lists. Lists of records are matched by
    ``id`` rather than by position, because the API is under no obligation
    to return a page in the order it last did and an index-wise comparison
    would read a reordering as every field changing at once.

    A record that has appeared is a report — it is the "new expansion or
    new cards" row. A record that has gone is a report too: a delisted card
    is data changing, not a schema breaking, and only a *field* can break a
    model.
    """
    found = Drift() if found is None else found

    if _kind(old) != _kind(new):
        found.retyped.append(
            Difference(path, f"was {_kind(old)}, is now {_kind(new)}")
        )
        return found

    if isinstance(old, dict):
        for key in old:
            here = f"{path}.{key}" if path else key
            if key not in new:
                found.removed.append(Difference(here, "gone from the response"))
            else:
                compare(old[key], new[key], here, found)
        for key in new:
            if key not in old:
                here = f"{path}.{key}" if path else key
                found.added.append(
                    Difference(here, f"new, holding {_kind(new[key])}")
                )
        return found

    if isinstance(old, list):
        if _identified(old) and _identified(new):
            _compare_records(old, new, path, found)
        else:
            if len(old) != len(new):
                found.counts.append(
                    Difference(path, f"held {len(old)} items, now holds {len(new)}")
                )
            for index, (before, after) in enumerate(zip(old, new)):
                compare(before, after, f"{path}[{index}]", found)
        return found

    if old != new:
        found.values.append(Difference(path, f"was {old!r}, is now {new!r}"))
    return found


def _identified(items: list[Any]) -> bool:
    """A list of records, as opposed to a list of values."""
    return bool(items) and all(
        isinstance(item, dict) and "id" in item for item in items
    )


def _compare_records(
    old: list[Any], new: list[Any], path: str, found: Drift
) -> None:
    before = {item["id"]: item for item in old}
    after = {item["id"]: item for item in new}
    appeared = sorted(set(after) - set(before))
    gone = sorted(set(before) - set(after))
    if appeared:
        found.counts.append(
            Difference(path, f"{len(appeared)} new record(s): {appeared[:5]}")
        )
    if gone:
        found.counts.append(
            Difference(path, f"{len(gone)} record(s) no longer returned: {gone[:5]}")
        )
    for identifier in sorted(set(before) & set(after)):
        compare(before[identifier], after[identifier], f"{path}[{identifier}]", found)


# --- the canary set --------------------------------------------------------


@dataclass(frozen=True)
class Canary:
    """One response the drift run re-fetches, and what it is there to catch."""

    name: str
    covers: str
    endpoint: str
    params: dict[str, Any]
    credits: int
    entry: str | None
    inside: str | None = None

    def expected(self) -> Any:
        """The corpus payload this canary is compared against.

        ``inside`` is for the one canary whose corpus copy is a record held
        inside a collection page rather than an entry of its own: the
        newest expansion has never been fetched on its own, and the page
        that holds it was paid for.
        """
        if self.entry is None:
            return None
        entry = fixture_corpus.read(fixture_corpus.RESPONSES / self.entry)
        payload = entry["payload"]
        if self.inside is None:
            return payload
        for record in payload.get("data", []):
            if record.get("id") == self.inside:
                return record
        raise KeyError(f"{self.inside} is not in {self.entry}")


def newest_expansion() -> tuple[str, str] | None:
    """The newest expansion in the corpus, and the page it was captured on.

    testing.md's second canary row. Read from the corpus rather than named
    here, so the canary follows the API rather than needing an edit every
    set release.
    """
    best: tuple[str, str, str] | None = None
    for path, entry in fixture_corpus.entries("pokemon"):
        if path.parent.name != "expansions" or not path.name.startswith("_page"):
            continue
        relative = fixture_corpus.relative(path) + ".json"
        for record in entry["payload"].get("data", []):
            released = record.get("release_date") or ""
            if record.get("id") and (best is None or released > best[0]):
                best = (released, record["id"], relative)
    return (best[1], best[2]) if best else None


def canaries() -> list[Canary]:
    """One per row of testing.md's canary table, priced.

    The usage endpoint is free — api-endpoints.md records it as costing no
    credit — and underpins enforcement, which is why it is a canary at all.
    """
    found = newest_expansion()
    set_of_them = [
        Canary(
            name="one card",
            covers="one card per domain and shape: field-level changes",
            endpoint="/pokemon/v1/cards/me2-125",
            params={},
            credits=1,
            entry="pokemon/cards/me2-125.json",
        ),
        Canary(
            name="one sealed product",
            covers="the domain's other record shape",
            endpoint="/pokemon/v1/sealed/me1-s1",
            params={},
            credits=1,
            entry="pokemon/sealed/me1-s1.json",
        ),
        Canary(
            name="cards page one",
            covers="envelope and pagination changes",
            endpoint="/pokemon/v1/en/cards",
            params={"page": 1, "page_size": 100, "language": "en"},
            credits=1,
            entry="pokemon/cards/_page-1.json",
        ),
        Canary(
            name="expansions page one",
            covers="envelope changes, and new expansions",
            endpoint="/pokemon/v1/en/expansions",
            params={"page": 1, "page_size": 100, "language": "en"},
            credits=1,
            entry="pokemon/expansions/_page-1.json",
        ),
        Canary(
            name="the usage endpoint",
            covers="its shape underpins enforcement, and it is free",
            endpoint="/account/v1/usage",
            params={},
            credits=0,
            entry=None,
        ),
    ]
    if found is not None:
        identifier, page = found
        set_of_them.insert(
            2,
            Canary(
                name="the newest expansion",
                covers="new data, new enum values",
                endpoint=f"/pokemon/v1/en/expansions/{identifier}",
                params={"language": "en"},
                credits=1,
                entry=page,
                inside=identifier,
            ),
        )
    return set_of_them


def price() -> int:
    return sum(canary.credits for canary in canaries())


if __name__ == "__main__":
    for canary in canaries():
        print(f"{canary.credits:>2}  {canary.name:<24} {canary.endpoint}")
    print(f"{price():>2}  total")
