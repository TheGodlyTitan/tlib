"""
`/catalog random` against the cached card list.

The command passes the card it picked straight to `go_card_info`
without reading it, so the catalog here is a tuple of plain strings and
the view is a recorder. Building real `Card` objects would mean
building the series, expansion and set above each of them to prove a
one-line pick.
"""
from __future__ import annotations

from api.content.live import publish_catalog
from bot.cogs.catalog.commands import CatalogCommands

from tests.fakes import FakeAPI


class FakeCatalog:
    """Stands in for `Catalog`. The command reads `card_list` only."""

    def __init__(self, *cards: str) -> None:
        self.card_list = cards


class FakeBot:
    """Stands in for `BotClient`. The cog's `__init__` reads `icons`."""

    def __init__(self) -> None:
        self.api   = FakeAPI(None, config=None)
        self.icons = None


class RecordingView:
    """Records the card the command opened, in place of `CatalogView`."""

    def __init__(self) -> None:
        self.opened: str | None = None

    async def go_card_info(self, interaction, card: str) -> None:
        self.opened = card


async def test_random_opens_a_card_drawn_from_the_whole_catalog() -> None:
    # Thirty draws over three cards: asserting membership alone would
    # pass for `card_list[0]`, so the second assertion is what pins the
    # pick as a draw rather than a constant. A false red needs all
    # thirty to land on one card, at odds of 3 ** -29.
    # The real API and the real service behind it: reading the
    # published catalog is the whole of what the cog uses it for, and
    # no config section is touched because nothing here builds or syncs.
    catalog = FakeCatalog("c_one", "c_two", "c_three")
    publish_catalog(catalog)

    cog    = CatalogCommands(FakeBot())
    opened = set()

    for _ in range(30):
        view      = RecordingView()
        cog._view = lambda view=view: view
        await CatalogCommands.catalog_random.callback(cog, interaction=None)
        opened.add(view.opened)

    assert opened <= set(catalog.card_list)
    assert len(opened) > 1
