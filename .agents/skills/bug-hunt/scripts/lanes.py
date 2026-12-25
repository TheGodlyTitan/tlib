"""Split open findings into lanes that can be fixed at the same time."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath

from helpers import BATCH, CLOSED, SETTLED, SEVERITIES, is_none, words_in


@dataclass
class Entry:
    """One finding's row, its question, and the files its report lists."""

    ident:    str
    report:   str
    title:    str
    severity: str
    status:   str
    depends:  str = "none"
    after:    str = "none"
    commit:   str = "none"
    note:     str = "none"
    question: str = "none"
    answer:   str = "none"
    files:    list[str] = field(default_factory=list, kw_only=True)

    @property
    def module(self) -> str:
        """Return the module whose report holds the finding."""
        return PurePosixPath(self.report).stem

    @property
    def needs(self) -> list[str]:
        """Return the IDs that must be fixed for this fix to work."""
        return words_in(self.depends)

    @property
    def follows(self) -> list[str]:
        """Return the IDs whose fix goes first, needed or not."""
        return [*self.needs, *words_in(self.after)]

    @property
    def is_waiting(self) -> bool:
        """Return whether the fix needs an answer the owner has not given."""
        asked = not is_none(self.question)
        return self.status == "open" and asked and is_none(self.answer)

    @property
    def rank(self) -> tuple[bool, int, str]:
        """Return the sort key: closed last, worst first, then ID."""
        known = self.severity in SEVERITIES
        place = SEVERITIES.index(self.severity) if known else len(SEVERITIES)
        return self.status in CLOSED, place, self.ident


def select(
    entries: list[Entry],
    only:    set[str],
) -> tuple[dict[str, Entry], dict[str, str]]:
    """Return the findings ready to fix, and why each other open one is not."""
    ready:   dict[str, Entry] = {}
    skipped: dict[str, str]   = {}
    by_id = {entry.ident: entry for entry in entries}
    for entry in entries:
        if entry.status == "unverified":
            skipped[entry.ident] = "not checked yet"
        if entry.status != "open":
            continue
        if entry.is_waiting:
            skipped[entry.ident] = "waiting for the owner's answer"
        elif only and not only & {entry.ident, entry.severity}:
            skipped[entry.ident] = "outside --only"
        else:
            ready[entry.ident] = entry
    # Dropping one finding can strand another, so repeat until nothing changes.
    changed = True
    while changed:
        changed = False
        for ident, entry in list(ready.items()):
            for other in entry.needs:
                if other not in ready and by_id[other].status not in SETTLED:
                    skipped[ident] = f"depends on {other}, which is not being fixed"
                    del ready[ident]
                    changed = True
                    break
    return ready, skipped


def is_test(path: str) -> bool:
    """Return whether a file only holds tests."""
    name = PurePosixPath(path)
    return "tests" in name.parts or name.name.startswith("test_")


def group(ready: dict[str, Entry]) -> list[list[Entry]]:
    """Return findings joined by a shared source file or a set order."""
    parent = {ident: ident for ident in ready}

    def top(ident: str) -> str:
        while parent[ident] != ident:
            ident = parent[ident]
        return ident

    owner: dict[str, str] = {}
    for ident, entry in ready.items():
        # Added tests merge by keeping both sides, so they join nothing.
        for path in (name for name in entry.files if not is_test(name)):
            parent[top(ident)] = top(owner.setdefault(path, ident))
        for other in entry.follows:
            if other in ready:
                parent[top(ident)] = top(other)
    groups: dict[str, list[Entry]] = {}
    for ident, entry in ready.items():
        groups.setdefault(top(ident), []).append(entry)
    return list(groups.values())


def order(members: list[Entry]) -> list[Entry]:
    """Return a group worst first, with each fix after those it follows."""
    left   = sorted(members, key=lambda entry: entry.rank)
    result: list[Entry] = []
    while left:
        waiting = {entry.ident for entry in left}
        free    = next((e for e in left if not waiting & set(e.follows)), None)
        if free is None:
            raise ValueError(f"circular order among {sorted(waiting)}")
        result.append(free)
        left.remove(free)
    return result


def make_lanes(ready: dict[str, Entry]) -> list[list[list[Entry]]]:
    """Return lanes of batches. Two lanes never share a source file."""
    groups = [order(members) for members in group(ready)]
    groups.sort(key=lambda members: min(entry.rank for entry in members))
    lanes: list[list[Entry]] = []
    for members in groups:
        room = next((x for x in lanes if len(x) + len(members) <= BATCH), None)
        if room is None:
            lanes.append(members)
        else:
            room += members
    return [
        [lane[i : i + BATCH] for i in range(0, len(lane), BATCH)] for lane in lanes
    ]
