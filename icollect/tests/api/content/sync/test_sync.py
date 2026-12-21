from __future__ import annotations
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from lib.enums import ContentScope
from database.repositories import (
    ExpansionRepository,
    SeriesRepository,
    PrintRepository,
    CardRepository,
    SetRepository,
)
from api.content import (
    ContentSync,
    SyncConfig,
)

if TYPE_CHECKING:
    from pathlib import Path
    from database.types import AsyncSession
    from api.content import SyncReport


# The catalog these drive is written into `tmp_path`, because
# `SyncConfig.source` is the whole seam and the model deliberately
# does not check that the directory exists. The shipped tree under
# `data/content/` is deliberately left alone: the three `flow` tests in
# `tests/api/test_core.py` sync it at 28 seconds each, which is what put
# them in a tier of their own.


EXPANSIONS_DIR: str = "1 - Test"

SERIES: dict[str, Any] = {
    "id":             "tcg_test",
    "name":           "Test",
    "category":       "official",
    "release_date":   "1999-01-09",
    "weight":         1.0,
    "expansions_dir": f"{EXPANSIONS_DIR}/",
}

SET: dict[str, Any] = {
    "id":            "test_set",
    "name":          "Test Set",
    "printed_total": 2,
    "weight":        1.0,
    "cards_file":    "cards.yml",
    "rarities":      {"tcg_common": 100.0},
}

EXPANSION: dict[str, Any] = {
    "id":           "test1",
    "name":         "Test Expansion",
    "code":         "TE",
    "type":         "regular",
    "release_date": "1999-01-09",
    "weight":       1.0,
}

#: A card with two named variants. Its primary print is synthesised
#: rather than listed, which is how the shipped catalog authors one.
VARIED_CARD: dict[str, Any] = {
    "id":        "test1-1",
    "name":      "Varied",
    "supertype": "pokemon",
    "rarity":    "tcg_common",
    "weight":    1.0,
    "pokedex":   [25],
    "prints":    [
        {"variant": "Shadowless",  "chance": 5.0},
        {"variant": "1st Edition", "chance": 1.5},
    ],
}

#: A card with no `prints` key at all, so its one print is the
#: synthesised primary.
PLAIN_CARD: dict[str, Any] = {
    "id":        "test1-2",
    "name":      "Plain",
    "supertype": "pokemon",
    "rarity":    "tcg_common",
    "weight":    1.0,
}

#: What a fresh sync of `VARIED_CARD` and `PLAIN_CARD` writes, per
#: scope. Four prints: three for the varied card, one for the plain one.
FRESH_COUNTS: dict[ContentScope, int] = {
    ContentScope.SERIES:    1,
    ContentScope.EXPANSION: 1,
    ContentScope.SET:       1,
    ContentScope.CARD:      2,
    ContentScope.PRINT:     4,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def write_catalog(root: Path, cards: list[dict[str, Any]]) -> None:
    """
    Write a one-series, one-expansion, one-set catalog under `root`.

    Call it again with a different card list to stand for an edit to
    the source tree between two syncs.

    Parameters
    ----------
    root : `Path`
        The content root, which becomes `SyncConfig.source`.
    cards : `list[dict[str, Any]]`
        The raw card entries for the set's cards file.
    """
    expansions = root / EXPANSIONS_DIR
    (expansions / "cards").mkdir(parents=True, exist_ok=True)

    (root / "series.yml").write_text(
        yaml.safe_dump([SERIES]),
        encoding = "utf-8",
    )
    (expansions / "expansions.yml").write_text(
        yaml.safe_dump([{**EXPANSION, "sets": [SET]}]),
        encoding = "utf-8",
    )
    (expansions / "cards" / SET["cards_file"]).write_text(
        yaml.safe_dump(cards),
        encoding = "utf-8",
    )


async def sync(session: AsyncSession, source: Path) -> SyncReport:
    """
    Run one sync against a source tree.

    A manager is built per call rather than reused, because `_Registry`
    claims every ID it sees for the lifetime of the manager — a second
    `sync()` on the same instance would report the whole tree as
    duplicated.

    Parameters
    ----------
    session : `AsyncSession`
        The session to write through.
    source : `Path`
        The content root to read.

    Returns
    -------
    `SyncReport`
        What the run did.
    """
    manager = ContentSync(session, SyncConfig(source=source))
    return await manager.sync()


async def stored(session: AsyncSession) -> dict[ContentScope, list[str]]:
    """
    Return every content ID in the database, per scope.

    Parameters
    ----------
    session : `AsyncSession`
        The session to read through.

    Returns
    -------
    `dict[ContentScope, list[str]]`
        The IDs present, in each repository's default order.
    """
    repos = {
        ContentScope.SERIES:    SeriesRepository(session),
        ContentScope.EXPANSION: ExpansionRepository(session),
        ContentScope.SET:       SetRepository(session),
        ContentScope.CARD:      CardRepository(session),
        ContentScope.PRINT:     PrintRepository(session),
    }
    return {
        scope: [row.id for row in await repo.get_all()]
        for scope, repo in repos.items()
    }


async def print_ids(
    session: AsyncSession,
) -> dict[tuple[str, str | None], str]:
    """
    Return every print ID, keyed the way `_Existing.prints` keys them.

    Card and variant together, because a variant of `None` identifies
    the primary print and every card has one.

    Parameters
    ----------
    session : `AsyncSession`
        The session to read through.

    Returns
    -------
    `dict[tuple[str, str | None], str]`
        The stored ID per card and variant.
    """
    return {
        (row.card_id, row.variant): row.id
        for row in await PrintRepository(session).get_all()
    }


def counts(rows: dict[ContentScope, list[str]]) -> dict[ContentScope, int]:
    """Reduce the IDs `stored` returned to one row count per scope."""
    return {scope: len(ids) for scope, ids in rows.items()}


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def catalog(tmp_path: Path) -> Path:
    """
    A written content root holding one series, one expansion, one set
    and two cards.
    """
    write_catalog(tmp_path, [VARIED_CARD, PLAIN_CARD])
    return tmp_path


# ── A Fresh Sync ──────────────────────────────────────────────────────────────

async def test_a_fresh_sync_writes_the_whole_tree(
    session: AsyncSession,
    catalog: Path,
) -> None:
    await sync(session, catalog)

    rows = await stored(session)

    assert counts(rows) == FRESH_COUNTS
    assert rows[ContentScope.SERIES] == [SERIES["id"]]
    assert rows[ContentScope.CARD] == [VARIED_CARD["id"], PLAIN_CARD["id"]]

    # A primary print takes its card's own ID. Every other print takes
    # that ID plus `_N`, numbered from one in the order the variants are
    # authored, which is what `_suffix_of` reads back.
    varied = VARIED_CARD["id"]
    assert await print_ids(session) == {
        (varied, None):             varied,
        (varied, "Shadowless"):     f"{varied}_1",
        (varied, "1st Edition"):    f"{varied}_2",
        (PLAIN_CARD["id"], None):   PLAIN_CARD["id"],
    }


async def test_a_fresh_sync_tallies_every_row_as_created(
    session: AsyncSession,
    catalog: Path,
) -> None:
    report = await sync(session, catalog)

    assert {s: report.stats[s].created for s in ContentScope} == FRESH_COUNTS
    assert all(report.stats[s].updated == 0 for s in ContentScope)
    assert report.total_synced == sum(FRESH_COUNTS.values())
    assert report.ok
    assert report.committed
    assert report.warnings == []


# ── A Second Sync ─────────────────────────────────────────────────────────────

async def test_a_second_sync_leaves_the_rows_untouched(
    session: AsyncSession,
    catalog: Path,
) -> None:
    # The owned collections go in alongside the row counts because the
    # sync hands `rarities=` and `pokedex=` to `update` on every pass,
    # and an update that added rather than replaced would leave the five
    # scope counts untouched while doubling the tables beneath them.
    await sync(session, catalog)
    before    = await stored(session)
    rarities  = len(await SetRepository(session).get_all_owned())
    pokedex   = len(await CardRepository(session).get_all_owned())

    await sync(session, catalog)

    assert await stored(session) == before
    assert len(await SetRepository(session).get_all_owned()) == rarities
    assert len(await CardRepository(session).get_all_owned()) == pokedex
    assert (rarities, pokedex) == (1, 1)


async def test_a_second_sync_tallies_updates_and_no_inserts(
    session: AsyncSession,
    catalog: Path,
) -> None:
    await sync(session, catalog)

    report = await sync(session, catalog)

    assert all(report.stats[s].created == 0 for s in ContentScope)
    assert {s: report.stats[s].updated for s in ContentScope} == FRESH_COUNTS
    assert report.ok
    assert report.committed


# ── Print ID Reuse ────────────────────────────────────────────────────────────

async def test_a_resync_reuses_print_ids_when_variants_are_reordered(
    session: AsyncSession,
    catalog: Path,
) -> None:
    # The suffix on a non-primary print is positional, so this is the
    # case that separates reuse from re-minting: matched by variant
    # against `_Existing.prints` the IDs survive the reorder, and keyed
    # by position instead they swap, which is a different card copy
    # under every row that already pointed at one.
    await sync(session, catalog)
    before = await print_ids(session)

    reordered = {
        **VARIED_CARD,
        "prints": list(reversed(VARIED_CARD["prints"])),
    }
    write_catalog(catalog, [reordered, PLAIN_CARD])
    await sync(session, catalog)

    after = await print_ids(session)

    assert after == before
    # Spelled out, so the test says which ID each variant kept rather
    # than only that the two mappings match: `_1` stays with the variant
    # authored first on the previous sync, not with the one now in that
    # position.
    varied = VARIED_CARD["id"]
    assert after[varied, "Shadowless"]  == f"{varied}_1"
    assert after[varied, "1st Edition"] == f"{varied}_2"


# ── Additions And Removals ────────────────────────────────────────────────────

async def test_a_card_added_to_the_yaml_is_created_by_the_next_sync(
    session: AsyncSession,
    catalog: Path,
) -> None:
    await sync(session, catalog)

    added = {**PLAIN_CARD, "id": "test1-3", "name": "Added"}
    write_catalog(catalog, [VARIED_CARD, PLAIN_CARD, added])
    report = await sync(session, catalog)

    rows = await stored(session)

    assert rows[ContentScope.CARD] == [
        VARIED_CARD["id"], PLAIN_CARD["id"], added["id"],
    ]
    assert added["id"] in rows[ContentScope.PRINT]
    assert report.stats[ContentScope.CARD].created == 1
    assert report.stats[ContentScope.CARD].updated == 2
    assert report.stats[ContentScope.PRINT].created == 1


async def test_a_card_dropped_from_the_yaml_keeps_its_rows(
    session: AsyncSession,
    catalog: Path,
) -> None:
    # The sync is an upsert and nothing in `content/` deletes, so a card
    # removed from the source keeps its row and its prints. Players own
    # numbered copies of a print, so dropping the row underneath one is
    # not a thing a startup sync could do quietly — but neither is the
    # row reported, which leaves nothing in the report naming what the
    # database holds and the catalog no longer does.
    await sync(session, catalog)

    write_catalog(catalog, [VARIED_CARD])
    report = await sync(session, catalog)

    rows = await stored(session)

    assert PLAIN_CARD["id"] in rows[ContentScope.CARD]
    assert counts(rows) == FRESH_COUNTS
    assert report.stats[ContentScope.CARD].updated == 1
    assert report.stats[ContentScope.CARD].skipped == 0
    assert report.stats[ContentScope.CARD].failed == 0
    assert report.ok
    assert report.warnings == []
