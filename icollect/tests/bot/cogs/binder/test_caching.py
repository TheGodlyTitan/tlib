"""
When the binder re-reads the collection, and when it does not.

One read per open, and one more only when the player presses Refresh.
The four-level view reloaded on every move between levels, which is
where its freshness came from; with the levels gone, Refresh is the
only thing left that asks. Breaking the guard costs a query per arrow
press, per scope pick and per copy opened, and nothing visible — which
is exactly the kind of regression that survives a manual check.

`CountingCollection` stands in for `CollectionService` because
`test_holdings.py` owns what a load produces; what matters here is how
many of them the view asks for.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import contextlib

import pytest

from api.collection import CollectionHoldings
from bot.ui import (
    BinderView,
    BinderScope,
)

if TYPE_CHECKING:
    from api.content import Catalog
    from database.models import Player
    from .conftest import FakeBot, FakeInteraction


class CountingCollection:
    def __init__(self, holdings: CollectionHoldings) -> None:
        self.holdings = holdings
        self.loads    = 0

    async def load(self, player_id: int) -> CollectionHoldings:
        self.loads += 1
        return self.holdings


@pytest.fixture
def collection(store: Catalog) -> CountingCollection:
    return CountingCollection(CollectionHoldings.build((), store))


@pytest.fixture
def view(
    collection: CountingCollection,
    bot:        FakeBot,
    player:     Player,
) -> BinderView:
    @contextlib.asynccontextmanager
    async def factory():
        yield collection

    return BinderView(
        player_id = player.id,
        icons     = bot.icons,
        service   = factory,
        holdings  = collection.holdings,
    )


async def test_opening_the_binder_spends_no_query(
    view:        BinderView,
    collection:  CountingCollection,
    interaction: FakeInteraction,
) -> None:
    """
    The cog read the holdings to decide whether there was anything to
    open and handed them over, so the first render must not read them
    again.
    """
    await view.open(interaction)

    assert collection.loads == 0


async def test_a_page_turn_does_not_re_read_the_collection(
    view:        BinderView,
    collection:  CountingCollection,
    interaction: FakeInteraction,
) -> None:
    await view.open(interaction)

    await view.set_page(interaction, 1)
    await view.set_page(interaction, 2)

    assert collection.loads == 0


async def test_scoping_does_not_re_read_the_collection(
    view:        BinderView,
    collection:  CountingCollection,
    interaction: FakeInteraction,
) -> None:
    """
    Scoping is what the series and expansion pages became, and each of
    those used to cost a query. It is a filter over the loaded list
    now, so it costs none.
    """
    await view.open(interaction)

    await view.go_scope(interaction, BinderScope())

    assert collection.loads == 0


async def test_refresh_re_reads_the_collection_once(
    view:        BinderView,
    collection:  CountingCollection,
    interaction: FakeInteraction,
) -> None:
    await view.open(interaction)

    await view.refresh(interaction)

    assert collection.loads == 1


async def test_a_page_turn_after_a_refresh_is_still_free(
    view:        BinderView,
    collection:  CountingCollection,
    interaction: FakeInteraction,
) -> None:
    await view.refresh(interaction)

    await view.set_page(interaction, 1)

    assert collection.loads == 1
