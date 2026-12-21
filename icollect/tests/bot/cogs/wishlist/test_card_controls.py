from __future__ import annotations
from typing import TYPE_CHECKING

from bot.cogs.wishlist.commands import WishlistCommands
from bot.ui import WishlistButton
from bot.ui import WishPrintModal
from bot.embeds import (
    WishlistFullEmbed,
    WishUpdatedEmbed,
)
from bot.ui import CardInfoPage

from api.leveling import LevelingAPIConfig
from bot.cogs.wishlist import WishlistCogConfig

from .conftest import (
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from api.wishlist import WishlistService
    from bot.cogs.wishlist import WishlistCogConfig
    from bot.cogs.leveling import LevelingCogConfig
    from database.types import AsyncSession
    from api.content import Catalog


# This module pins the seam the catalog reaches the wishlist through:
# what `card_items` offers, and what a click does with it. The
# catalog's own side is one `extend` call, exercised at the bottom
# through a real `CardInfoPage`.


# ── What The Catalog Is Offered ───────────────────────────────────────────────

def test_card_items_offers_a_button_for_a_wishable_card(
    cog:     WishlistCommands,
    store:   Catalog,
    catalog: dict,
) -> None:
    card  = store.card(catalog["charizard"].id)
    items = cog.card_items(card)

    assert len(items) == 1
    assert isinstance(items[0], WishlistButton)


def test_card_items_offers_nothing_when_every_print_is_unwishable(
    cog:     WishlistCommands,
    store:   Catalog,
    catalog: dict,
) -> None:
    """
    A card nobody may wish for gets no control.

    A button that always refuses would read worse than its absence,
    and the catalog cannot know the rule, so the decision is made
    here.
    """
    card = store.card(catalog["mewtwo"].id)

    assert cog.card_items(card) == []


def test_card_items_offers_nothing_while_the_extension_is_disabled(
    session:  AsyncSession,
    store:    Catalog,
    catalog:  dict,
    leveling: LevelingAPIConfig,
) -> None:
    switch = WishlistCogConfig(enabled=False)
    bot    = FakeBot(session, build_config(), store, leveling, switch)
    cog    = WishlistCommands(bot, switch)

    card = store.card(catalog["charizard"].id)

    assert cog.card_items(card) == []


def test_card_items_reads_the_switch_live(
    cog:     WishlistCommands,
    bot:     FakeBot,
    store:   Catalog,
    catalog: dict,
) -> None:
    """
    The admin panel flips `enabled` on the loaded config object.

    A cog that captured the value at construction would keep offering
    the button until the next restart.
    """
    card = store.card(catalog["charizard"].id)
    assert cog.card_items(card) != []

    bot.app_config.discord.wishlist.enabled = False

    assert cog.card_items(card) == []


# ── Clicking The Button ───────────────────────────────────────────────────────

async def test_the_button_opens_the_picker_for_a_registered_player(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card        = store.card(catalog["charizard"].id)
    button      = cog.card_items(card)[0]
    interaction = FakeInteraction(bot, user)

    await button.callback(interaction)

    modal = interaction.response.modal
    assert isinstance(modal, WishPrintModal)
    assert "Charizard" in modal.title


async def test_the_picker_omits_an_unwishable_print(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card        = store.card(catalog["charizard"].id)
    button      = cog.card_items(card)[0]
    interaction = FakeInteraction(bot, user)

    await button.callback(interaction)

    options = interaction.response.modal.prints.component.options
    values  = {option.value for option in options}

    assert catalog["unwishable"].id not in values
    assert len(values) == 3


async def test_the_picker_opens_with_current_wishes_ticked(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]
    await service.set_card_wishes(registered, card, [holo.id])

    button      = cog.card_items(card)[0]
    interaction = FakeInteraction(bot, user)
    await button.callback(interaction)

    options = interaction.response.modal.prints.component.options
    ticked  = {option.value for option in options if option.default}

    assert ticked == {holo.id}


async def test_the_button_refuses_an_unregistered_player(
    cog:     WishlistCommands,
    bot:     FakeBot,
    user:    FakeUser,
    store:   Catalog,
    catalog: dict,
) -> None:
    """
    The account gate is on the click, not on the render.

    `Page.build_items` is synchronous and cannot read an account
    status, so the button is offered to everyone and the refusal
    happens here instead.
    """
    card        = store.card(catalog["charizard"].id)
    button      = cog.card_items(card)[0]
    interaction = FakeInteraction(bot, user)

    await button.callback(interaction)

    assert interaction.response.modal is None
    assert interaction.embed is not None


# ── Submitting The Picker ─────────────────────────────────────────────────────

async def test_submitting_the_picker_writes_and_confirms(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card   = store.card(catalog["charizard"].id)
    button = cog.card_items(card)[0]

    opening = FakeInteraction(bot, user)
    await button.callback(opening)

    holo       = catalog["charizard_prints"][1]
    submitting = FakeInteraction(bot, user)
    await opening.response.modal._on_submit(submitting, [holo.id])

    assert isinstance(submitting.embed, WishUpdatedEmbed)
    assert await service.count_wishes(registered) == 1


async def test_submitting_nothing_clears_the_card_and_says_so(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]
    await service.set_card_wishes(registered, card, [holo.id])

    button  = cog.card_items(card)[0]
    opening = FakeInteraction(bot, user)
    await button.callback(opening)

    submitting = FakeInteraction(bot, user)
    await opening.response.modal._on_submit(submitting, [])

    assert "off your wishlist" in submitting.embed.description
    assert await service.count_wishes(registered) == 0


async def test_a_submit_past_the_cap_reports_the_overflow(
    session:    AsyncSession,
    store:      Catalog,
    catalog:    dict,
    user:       FakeUser,
    leveling:   LevelingCogConfig,
    registered: int,
) -> None:
    """
    `Modal.on_error` is not the cog's handler.

    An uncaught `WishlistFullError` would render as an internal error
    rather than as the refusal the player should read, so the submit
    path catches it itself.
    """
    bot = FakeBot(session, build_config(max_entries=1), store, leveling)
    cog = WishlistCommands(bot, bot.app_config.discord.wishlist)

    card   = store.card(catalog["charizard"].id)
    button = cog.card_items(card)[0]

    opening = FakeInteraction(bot, user)
    await button.callback(opening)

    prints     = [p.id for p in catalog["charizard_prints"]]
    submitting = FakeInteraction(bot, user)
    await opening.response.modal._on_submit(submitting, prints)

    embed = submitting.embed
    assert isinstance(embed, WishlistFullEmbed)
    assert "`3`" in embed.description
    assert "`1`" in embed.description


# ── The Catalog's Own Side ────────────────────────────────────────────────────

class FakeCatalogView:
    """Carries only the callback `CardInfoPage` binds to Back."""

    async def go_back_from_card(self, interaction) -> None: ...


def test_the_card_page_renders_whatever_the_handle_returns(
    cog:     WishlistCommands,
    bot:     FakeBot,
    store:   Catalog,
    catalog: dict,
) -> None:
    card = store.card(catalog["charizard"].id)
    page = CardInfoPage(FakeCatalogView(), bot.icons, card, cog)

    items = page.build_items()

    assert any(isinstance(item, WishlistButton) for item in items)


def test_the_card_page_renders_without_a_handle(
    bot:     FakeBot,
    store:   Catalog,
    catalog: dict,
) -> None:
    """
    A wishlist that never loaded leaves the catalog working.

    `ExtensionLoader` isolates a failing extension, and the handle
    defaults to None so the catalog keeps its own page rather than
    failing to build one.
    """
    card = store.card(catalog["charizard"].id)
    page = CardInfoPage(FakeCatalogView(), bot.icons, card)

    items = page.build_items()

    assert len(items) == 1
    assert not any(isinstance(item, WishlistButton) for item in items)
