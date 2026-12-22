"""Find whether MTG keywords are unique by card type, supertype or subtype.

A classifier is "unique" when no keyword appears under more than one of its
values: if any keyword is in both by_subtype["Elf"] and by_subtype["Goblin"],
keywords are not unique by subtype. The summary is printed, and every shared
keyword with the groups it appears in is written to REPORT.
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from scrydex import MTGClient, ScrydexConfig
from scrydex.utils import setup_logging
from scrydex.mtg import CardType, Keyword, Supertype

setup_logging(level=logging.DEBUG)

LOG = logging.getLogger("scripts.mtg_keyword_organizer")

REPORT = Path("mtg_keyword_report.txt")

config = ScrydexConfig(
    db_path="scrydex.db"
)


type MappedKeywords[T: str] = dict[T, set[Keyword]]


def _values(value: Any) -> list[Any]:
    """Normalise a field to a list: None -> [], one value -> [value], a list -> itself."""
    if value is None:
        return []
    if isinstance(value, str):  # enums here are str subclasses, so check before Iterable
        return [value]
    if isinstance(value, Iterable):
        return list(value)
    return [value]


def _record[T: str](
    mapping: MappedKeywords[T],
    unclassified: set[Keyword],
    keys: list[T],
    keywords: list[Keyword],
) -> None:
    """Add a card's keywords under each of its values, or to `unclassified` if it has none."""
    if not keys:
        unclassified.update(keywords)
        return
    for key in keys:
        mapping.setdefault(key, set()).update(keywords)


def _analyse[T: str](
    name: str,
    mapping: MappedKeywords[T],
    unclassified: set[Keyword],
) -> tuple[str, list[str]]:
    """Return a one-line verdict and the detailed lines for one classifier."""
    owners: dict[Keyword, set[str]] = defaultdict(set)
    for key, keywords in mapping.items():
        for keyword in keywords:
            owners[keyword].add(str(key))

    shared = {kw: keys for kw, keys in owners.items() if len(keys) > 1}
    verdict = "UNIQUE" if not shared else "NOT unique"

    summary = (
        f"{name:<10} {verdict:<11} "
        f"{len(mapping)} groups, {len(owners)} keywords, "
        f"{len(owners) - len(shared)} in exactly one group, {len(shared)} shared"
    )

    lines = [f"== {name} ==", summary]
    if unclassified:
        lines.append(f"{len(unclassified)} keywords also appear on cards with no {name}")
    for keyword, keys in sorted(shared.items(), key=lambda kv: (-len(kv[1]), str(kv[0]))):
        lines.append(f"  {keyword} ({len(keys)}): {', '.join(sorted(keys))}")
    lines.append("")

    return summary, lines


async def main() -> None:

    by_type: MappedKeywords[CardType] = dict()
    by_supertype: MappedKeywords[Supertype] = dict()
    by_subtype: MappedKeywords[str] = dict()

    no_type: set[Keyword] = set()
    no_supertype: set[Keyword] = set()
    no_subtype: set[Keyword] = set()

    count = 0
    async with MTGClient(config) as client:
        async for card in client.get_all_cards():
            count += 1

            keywords = _values(card.keywords)
            if not keywords:
                continue

            _record(by_type, no_type, _values(card.types), keywords)
            _record(by_supertype, no_supertype, _values(card.supertypes), keywords)
            _record(by_subtype, no_subtype, _values(card.subtypes), keywords)

    LOG.info("Read %d cards", count)

    summaries: list[str] = []
    report: list[str] = [f"{count} cards read", ""]
    for name, mapping, unclassified in (
        ("type", by_type, no_type),
        ("supertype", by_supertype, no_supertype),
        ("subtype", by_subtype, no_subtype),
    ):
        summary, lines = _analyse(name, mapping, unclassified)
        summaries.append(summary)
        report.extend(lines)

    print("\n".join(summaries))
    REPORT.write_text("\n".join(report), encoding="utf-8")
    print(f"\nFull report: {REPORT.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())