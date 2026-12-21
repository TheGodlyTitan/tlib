"""
The four resolve-or-raise lookups behind a catalog miss.

A catalog miss is ambiguous on its own: the user mistyped, or the
catalog has not rebuilt since the content sync. `in_database` is what
resolves it, and it is read straight off the database rather than off
the projection that just missed.

Every row the `seeded` fixture persists is in the snapshot too, so a
stale row here is one persisted after `content` was built. That is the
real condition, and it is the only way to reach `in_database=True`.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.content import (
    ExpansionNotFoundError,
    CategoryNotFoundError,
    SeriesNotFoundError,
    CardNotFoundError,
    ContentService,
)
from api.content.live import publish_catalog
from database.repositories import CardRepository
from lib.enums import SeriesCategory

from tests.database.helpers import persist
from tests.database.factories import (
    build_expansion,
    build_series,
    build_card,
)

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.content import Catalog


# ── Cards ─────────────────────────────────────────────────────────────────────

async def test_a_catalog_card_resolves_without_asking_the_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    card = await content.require_card(seeded["pikachu"].id)

    assert card.id == seeded["pikachu"].id


async def test_a_card_synced_after_the_build_reports_in_database(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    """
    The stale-catalog case, which is the whole reason `in_database`
    exists: the row is there and the snapshot predates it, so the
    embed sends the user to an admin rather than telling them they
    mistyped.
    """
    unbuilt = build_card(seeded["base"].id, name="Mew")
    await persist(session, unbuilt)

    with pytest.raises(CardNotFoundError) as raised:
        await content.require_card(unbuilt.id)

    assert raised.value.in_database is True
    assert raised.value.entity_id == unbuilt.id


async def test_an_unknown_card_id_reports_not_in_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    with pytest.raises(CardNotFoundError) as raised:
        await content.require_card("card_nobody_authored")

    assert raised.value.in_database is False


async def test_a_soft_deleted_card_reports_not_in_database(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    """
    A soft-deleted card is outside the repository's visible scope, so
    this reports False.

    That is the answer the caller wants rather than a technicality: the
    row survives for the copies that point at it, but the card has been
    withdrawn from the catalog, and telling a user the catalog needs a
    rebuild would send them to an admin over content that is gone on
    purpose.
    """
    withdrawn = build_card(seeded["base"].id, name="Mew")
    await persist(session, withdrawn)
    await CardRepository(session).soft_delete(withdrawn.id)

    with pytest.raises(CardNotFoundError) as raised:
        await content.require_card(withdrawn.id)

    assert raised.value.in_database is False


# ── Series ────────────────────────────────────────────────────────────────────

async def test_a_catalog_series_resolves_without_asking_the_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    series = await content.require_series(seeded["vintage"].id)

    assert series.id == seeded["vintage"].id


async def test_a_series_synced_after_the_build_reports_in_database(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    unbuilt = build_series(name="Unbuilt")
    await persist(session, unbuilt)

    with pytest.raises(SeriesNotFoundError) as raised:
        await content.require_series(unbuilt.id)

    assert raised.value.in_database is True


async def test_an_unknown_series_id_reports_not_in_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    with pytest.raises(SeriesNotFoundError) as raised:
        await content.require_series("tcg_series_unreleased")

    assert raised.value.in_database is False


# ── Expansions ────────────────────────────────────────────────────────────────

async def test_a_catalog_expansion_resolves_without_asking_the_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    expansion = await content.require_expansion(seeded["old_expansion"].id)

    assert expansion.id == seeded["old_expansion"].id


async def test_an_expansion_synced_after_the_build_reports_in_database(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    unbuilt = build_expansion(seeded["vintage"].id, name="Unbuilt")
    await persist(session, unbuilt)

    with pytest.raises(ExpansionNotFoundError) as raised:
        await content.require_expansion(unbuilt.id)

    assert raised.value.in_database is True


async def test_an_unknown_expansion_id_reports_not_in_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    with pytest.raises(ExpansionNotFoundError) as raised:
        await content.require_expansion("exp_unreleased")

    assert raised.value.in_database is False


# ── Categories ────────────────────────────────────────────────────────────────

async def test_a_catalog_category_resolves(
    content: ContentService,
    seeded:  dict,
) -> None:
    category = await content.require_category(SeriesCategory.OFFICIAL)

    assert category.type is SeriesCategory.OFFICIAL


async def test_a_category_with_no_series_reports_not_in_database(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    A category is derived from the series at build time, so there is no
    table to fall back on and `in_database` can only ever be False.
    """
    with pytest.raises(CategoryNotFoundError) as raised:
        await content.require_category(SeriesCategory.POCKET)

    assert raised.value.in_database is False
    assert raised.value.entity_id == SeriesCategory.POCKET.value


# ── Each Lookup Reads Its Own Table ───────────────────────────────────────────

async def test_each_lookup_looks_at_its_own_table(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    A series id handed to the card lookup reports False, and the
    reverse.

    Three lookups over three repositories is exactly the shape that
    survives a copy-paste with one name left unchanged, and the three
    ids share no format, so nothing else would catch it.
    """
    series_id = seeded["vintage"].id
    card_id   = seeded["pikachu"].id

    with pytest.raises(CardNotFoundError) as card:
        await content.require_card(series_id)

    with pytest.raises(SeriesNotFoundError) as series:
        await content.require_series(card_id)

    with pytest.raises(ExpansionNotFoundError) as expansion:
        await content.require_expansion(card_id)

    assert card.value.in_database is False
    assert series.value.in_database is False
    assert expansion.value.in_database is False


# ── Without A Database ────────────────────────────────────────────────────────

async def test_a_service_with_no_session_reports_not_in_database(
    snapshot: Catalog,
    seeded:   dict,
) -> None:
    """
    `__main__.startup` and the suites construct a service with no
    session, so a lookup on one has to answer rather than raise over
    the missing session.
    """
    publish_catalog(snapshot)
    sessionless = ContentService(config=None)

    with pytest.raises(CardNotFoundError) as raised:
        await sessionless.require_card("card_nobody_authored")

    assert raised.value.in_database is False


async def test_a_failing_repository_still_raises_the_not_found(
    snapshot: Catalog,
    seeded:   dict,
    caplog:   pytest.LogCaptureFixture,
) -> None:
    """
    A database outage must not turn a not-found into a broken command.

    The session here is a bare `object()`, so the repository raises on
    its first read. The miss is still the truth reported, and the
    failure is logged rather than propagated.
    """
    publish_catalog(snapshot)
    broken = ContentService(object(), config=None)

    with caplog.at_level("ERROR"):
        with pytest.raises(CardNotFoundError) as raised:
            await broken.require_card("card_nobody_authored")

    assert raised.value.in_database is False
    assert "Existence check failed" in caplog.text
