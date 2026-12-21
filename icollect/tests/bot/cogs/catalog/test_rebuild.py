"""
A `CatalogView` that outlives the catalog it opened.

The view holds its hierarchy as IDs and resolves them against the
published catalog on every render, so an admin rebuild reaches a view
that is already open. Nothing else in this suite builds a view, and no
command can see this: it only shows up over the three minutes one stays
open.

Driven through `_load()` and then `_current_page()`, the order
`show_page` runs them in. `show_page` itself answers a live interaction
and renders an embed from a real icon registry.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from database.repositories import SeriesRepository

from api.content import CatalogBuilder
from api.content.live import publish_catalog

from bot.ui import CatalogView
from bot.ui.pages.catalog import (
    ExpansionCatalogPage,
    CatalogMenuPage,
)

from tests.database.helpers import persist
from tests.database.factories import build_series
from tests.fakes import FakeAPI

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.content import Catalog
    from database.models import SeriesRow
    from database.types import AsyncSession


class FakeUser:
    """Stands in for `discord.User`. The view logs its name and ID."""

    name = "tester"
    id   = 1


class FakeInteraction:
    """Stands in for `discord.Interaction`, which needs a gateway."""

    user = FakeUser()


async def _nothing(interaction) -> None:
    """Stand in for `show_page`, whose render needs a live interaction."""


@pytest_asyncio.fixture
async def series(session: AsyncSession) -> SeriesRow:
    """One series, and a second so a rebuild without the first is not empty."""
    opened = build_series(name="Opened")
    other  = build_series(name="Other")
    await persist(session, opened, other)
    return opened


@pytest.fixture
def make_catalog(session: AsyncSession) -> Callable[[], Awaitable[Catalog]]:
    """Build a `Catalog` from the database as it stands."""
    async def make() -> Catalog:
        return await CatalogBuilder(session, measure_size=False).build()
    return make


@pytest_asyncio.fixture
async def opened(
    series:       SeriesRow,
    make_catalog: Callable[[], Awaitable[Catalog]],
) -> CatalogView:
    """A view sitting on `series`, with that catalog published."""
    built = await make_catalog()
    publish_catalog(built)

    # The real provider as the view's factory, which is what the cog
    # hands it: every render opens a `ContentService` of its own and
    # reads whatever has been published by then.
    api = FakeAPI(None, config=None)

    view           = CatalogView(None, api.content)
    view.show_page = _nothing

    await view.go_expansion_catalog(
        FakeInteraction(), built.series_by_id(series.id),
    )
    return view


async def test_an_open_view_renders_the_series_out_of_the_newest_catalog(
    session:      AsyncSession,
    series:       SeriesRow,
    opened:       CatalogView,
    make_catalog: Callable[[], Awaitable[Catalog]],
) -> None:
    rebuilt = await make_catalog()
    publish_catalog(rebuilt)

    await opened._load()
    page = opened._current_page()

    # Identity, not equality: equal `Series` objects would pass for a view
    # still holding the one it opened, which is the bug this closes.
    assert isinstance(page, ExpansionCatalogPage)
    assert page._series is rebuilt.series_by_id(series.id)


async def test_a_series_the_rebuild_dropped_sends_the_view_to_the_menu(
    session:      AsyncSession,
    series:       SeriesRow,
    opened:       CatalogView,
    make_catalog: Callable[[], Awaitable[Catalog]],
) -> None:
    await SeriesRepository(session).soft_delete(series.id)
    publish_catalog(await make_catalog())

    await opened._load()
    page = opened._current_page()

    assert isinstance(page, CatalogMenuPage)
    assert opened._series is None
