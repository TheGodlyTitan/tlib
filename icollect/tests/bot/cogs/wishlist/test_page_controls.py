from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from bot.cogs.wishlist.commands import WishlistCommands
from bot.ui import (
    EditWishesButton,
    EditWishesModal,
    WishEntrySelect,
    WishPrintModal,
)
from bot.ui import (
    ProfileSection,
    WishlistView,
    ProfileEntry,
)
from bot.ui import CallbackButton

from api.leveling import LevelingAPIConfig
from bot.cogs.wishlist import WishlistCogConfig

from .conftest import (
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.wishlist import WishlistService
    from bot.cogs.wishlist import WishlistCogConfig
    from bot.cogs.leveling import LevelingCogConfig
    from database.types import AsyncSession
    from api.content import Catalog, Card

    type PageFactory = Callable[
        [Card, list[str]],
        Awaitable[WishlistView],
    ]


def _items(view: WishlistView) -> dict[type, object]:
    """
    The current page's components, keyed by class, for a shape
    assertion.

    Built from the page rather than read off `view.children`, which
    is empty until a render: `show_page` is what adds them.
    """
    page = view._current_page()
    return {type(item): item for item in page.build_items()}


@pytest.fixture
def make_page(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    service:     WishlistService,
    registered:  int,
) -> PageFactory:
    """
    Wish for one card's prints and return the page `/wishlist` sends.

    Every test of a control needs a page over known wishes, and the
    command is the only thing that builds one with its callbacks wired
    to the cog.
    """
    async def make(card: Card, wished: list[str]) -> WishlistView:
        await service.set_card_wishes(registered, card, wished)
        await WishlistCommands.wishlist.callback(cog, interaction)
        return interaction.sent[0]["view"]

    return make


class FakeCatalog:
    """
    Stands in for the catalog cog, recording what it was asked to open.

    The page reaches the catalog by cog name rather than by import, so
    a double registered under that name is the whole seam.

    Attributes
    ----------
    opened : `list`
        One entry per card opened, in order.
    """

    def __init__(self) -> None:
        self.opened: list = []

    async def open_card(self, interaction, card) -> None:
        self.opened.append(card)


class FakeProfile:
    """
    Stands in for the profile cog, recording who it was asked to open.

    The page reaches the profile by cog name rather than by import, so
    a double registered under that name is the whole seam.

    Attributes
    ----------
    opened : `list`
        One entry per profile opened, as `(target, is_self)`.
    """

    def __init__(self) -> None:
        self.opened: list = []

    async def open_profile(self, interaction, target, *, is_self) -> None:
        self.opened.append((target, is_self))


# ── The Profile Entry ─────────────────────────────────────────────────────────

def test_the_cog_satisfies_the_profile_section_protocol(
    cog: WishlistCommands,
) -> None:
    """
    The wishlist is a profile section by shape, not by inheritance.

    `ProfileSection` is a `Protocol`, so this package never imports
    the profile to declare itself one, and the dependency runs only
    from the hub outward.
    """
    assert isinstance(cog, ProfileSection)


def test_profile_entry_offers_an_option_on_your_own_profile(
    cog: WishlistCommands,
) -> None:
    item = cog.profile_entry(800_001, is_self=True)

    assert isinstance(item, ProfileEntry)
    assert item.label == "Wishlist"


async def test_the_profile_option_opens_the_list_beside_the_profile(
    cog:        WishlistCommands,
    bot:        FakeBot,
    user:       FakeUser,
    registered: int,
) -> None:
    """
    The pick arrives on an interaction nothing has deferred, and
    `show_page` only ever edits. An ephemeral deferral is what gives
    the list a message of its own; a bare one would edit the profile
    the select sits on and the player would lose it.
    """
    # Not the shared `interaction` fixture, which arrives deferred as
    # `@defer` would leave it. A component carries no decorators.
    clicking     = FakeInteraction(bot, user)
    entry        = cog.profile_entry(registered, is_self=True)
    bot.get_user = lambda _id: user

    await entry.on_click(clicking)

    assert clicking.response.ephemeral is True
    assert len(clicking.sent) == 1


def test_profile_entry_offers_an_option_on_somebody_elses_profile(
    cog: WishlistCommands,
) -> None:
    """
    A wishlist is public to registered players.

    Reading somebody else's is the point of the feature, so unlike
    settings this section applies either way. Only the wording
    differs, which is what `is_self` decides here.
    """
    item = cog.profile_entry(800_002, is_self=False)

    assert isinstance(item, ProfileEntry)
    assert "they want" in item.summary


def test_profile_entry_offers_nothing_while_the_extension_is_disabled(
    session:  AsyncSession,
    store:    Catalog,
    leveling: LevelingAPIConfig,
) -> None:
    switch = WishlistCogConfig(enabled=False)
    bot    = FakeBot(session, build_config(), store, leveling, switch)
    cog    = WishlistCommands(bot, switch)

    assert cog.profile_entry(800_001, is_self=True) is None


# ── The Page's Controls ───────────────────────────────────────────────────────

async def test_your_own_list_is_sent_with_controls(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    service:     WishlistService,
    store:       Catalog,
    catalog:     dict,
    registered:  int,
) -> None:
    card = store.card(catalog["charizard"].id)
    await service.set_card_wishes(
        registered, card, [catalog["charizard_prints"][1].id],
    )

    await WishlistCommands.wishlist.callback(cog, interaction)

    view = interaction.sent[0]["view"]
    assert isinstance(view, WishlistView)
    assert WishEntrySelect in _items(view)
    assert EditWishesButton in _items(view)
    assert CallbackButton in _items(view)


async def test_somebody_elses_list_is_sent_without_controls(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    accounts,
    other:       FakeUser,
    registered:  int,
) -> None:
    """
    Only the owner gets controls.

    A reader seeing an Edit Wishlist button on a list they cannot
    change would be a control that can only refuse.
    """
    await accounts.register(other.id, {})

    await WishlistCommands.wishlist.callback(cog, interaction, user=other)

    assert "view" not in interaction.sent[0]


async def test_an_empty_own_list_keeps_only_the_back_button(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    """
    A select with no options is rejected by Discord.

    An empty wishlist therefore carries neither the select nor the
    edit control, and keeps only the way out of the page.
    """
    await WishlistCommands.wishlist.callback(cog, interaction)

    view = interaction.sent[0]["view"]
    assert list(_items(view)) == [CallbackButton]


# ── Opening A Wish ────────────────────────────────────────────────────────────

async def test_picking_a_wish_opens_its_card_page(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    bot:         FakeBot,
    user:        FakeUser,
    service:     WishlistService,
    store:       Catalog,
    catalog:     dict,
    registered:  int,
) -> None:
    """
    The select navigates rather than editing.

    Dropping a wish is done from the card, where the print picker
    lists every print of it, so the page hands the card off to the
    catalog and renders nothing itself.
    """
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]
    await service.set_card_wishes(registered, card, [holo.id])
    await WishlistCommands.wishlist.callback(cog, interaction)
    view = interaction.sent[0]["view"]

    opened = FakeCatalog()
    bot.cogs["CatalogCommands"] = opened

    await view.open_card(FakeInteraction(bot, user), store.print(holo.id))

    assert opened.opened == [card]


async def test_picking_a_wish_falls_back_to_the_print_picker(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    bot:         FakeBot,
    user:        FakeUser,
    service:     WishlistService,
    store:       Catalog,
    catalog:     dict,
    registered:  int,
) -> None:
    """
    A catalog that is not loaded still leaves the player somewhere.

    `bot.cogs` is empty here, which is the state of a bot the catalog
    failed to load into. The print picker is opened directly rather
    than the select doing nothing.
    """
    card = store.card(catalog["charizard"].id)
    holo = catalog["charizard_prints"][1]
    await service.set_card_wishes(registered, card, [holo.id])
    await WishlistCommands.wishlist.callback(cog, interaction)
    view = interaction.sent[0]["view"]

    picking = FakeInteraction(bot, user)
    await view.open_card(picking, store.print(holo.id))

    assert isinstance(picking.response.modal, WishPrintModal)


# ── Editing The List ──────────────────────────────────────────────────────────

async def test_editing_opens_the_modal_without_writing(
    bot:       FakeBot,
    user:      FakeUser,
    service:   WishlistService,
    make_page: PageFactory,
    store:     Catalog,
    catalog:   dict,
) -> None:
    card = store.card(catalog["charizard"].id)
    view = await make_page(card, [catalog["charizard_prints"][1].id])

    clicking = FakeInteraction(bot, user)
    await view.open_editor(clicking)

    assert isinstance(clicking.response.modal, EditWishesModal)
    assert await service.count_wishes(user.id) == 1


async def test_the_modal_offers_every_wish_and_demands_none(
    bot:       FakeBot,
    user:      FakeUser,
    make_page: PageFactory,
    store:     Catalog,
    catalog:   dict,
) -> None:
    """
    Both controls are optional, which is what makes a submit cancellable.

    Discord is what enforces that: a required select would refuse an
    empty submit, and the page would have no way back out of the modal
    other than dismissing it.
    """
    card   = store.card(catalog["charizard"].id)
    wished = [p.id for p in catalog["charizard_prints"]]
    view   = await make_page(card, wished)

    clicking = FakeInteraction(bot, user)
    await view.open_editor(clicking)

    modal  = clicking.response.modal
    select = modal.wishes.component

    assert {option.value for option in select.options} == set(wished)
    assert select.max_values == len(wished)
    assert select.required is False
    assert modal.clear.component.required is False
    assert all(option.emoji is not None for option in select.options)


async def test_removing_the_picked_wishes_leaves_the_rest(
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    make_page:  PageFactory,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card               = store.card(catalog["charizard"].id)
    plain, holo, first = catalog["charizard_prints"]
    view = await make_page(card, [plain.id, holo.id, first.id])

    await view.apply_edit(FakeInteraction(bot, user), [holo.id], False)

    snapshot = await service.load(registered)
    assert {p.id for p in snapshot.prints} == {plain.id, first.id}


async def test_ticking_the_box_empties_the_whole_list(
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    make_page:  PageFactory,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    card   = store.card(catalog["charizard"].id)
    wished = [p.id for p in catalog["charizard_prints"]]
    await make_page(card, wished)
    view = await make_page(card, wished)

    await view.apply_edit(FakeInteraction(bot, user), [], True)

    assert await service.count_wishes(registered) == 0


async def test_ticking_the_box_beats_the_wishes_picked_with_it(
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    make_page:  PageFactory,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    """
    A submit asking for the whole list has asked for the picks in it.

    Treating the two as a contradiction would mean refusing a submit
    that is not ambiguous, so the tick wins instead.
    """
    card   = store.card(catalog["charizard"].id)
    wished = [p.id for p in catalog["charizard_prints"]]
    view   = await make_page(card, wished)

    await view.apply_edit(FakeInteraction(bot, user), [wished[0]], True)

    assert await service.count_wishes(registered) == 0


async def test_submitting_neither_leaves_the_list_alone(
    bot:        FakeBot,
    user:       FakeUser,
    service:    WishlistService,
    make_page:  PageFactory,
    store:      Catalog,
    catalog:    dict,
    registered: int,
) -> None:
    """
    The empty submit is the modal's cancel, so it must not write.

    Dismissing the modal never reaches `on_submit` at all; this is the
    other way out of it.
    """
    card   = store.card(catalog["charizard"].id)
    wished = [p.id for p in catalog["charizard_prints"]]
    view   = await make_page(card, wished)

    await view.apply_edit(FakeInteraction(bot, user), [], False)

    assert await service.count_wishes(registered) == len(wished)


async def test_emptying_the_list_redraws_the_page_with_only_back(
    bot:       FakeBot,
    user:      FakeUser,
    make_page: PageFactory,
    store:     Catalog,
    catalog:   dict,
) -> None:
    """
    The modal's submit redraws the page its button sat on.

    An emptied list has nothing to open and nothing to edit, so the
    redraw leaves the page with the way out of it and nothing else.
    """
    card = store.card(catalog["charizard"].id)
    view = await make_page(card, [catalog["charizard_prints"][1].id])

    confirming = FakeInteraction(bot, user)
    await view.apply_edit(confirming, [], True)

    assert list(_items(view)) == [CallbackButton]
    assert "Nothing here yet" in confirming.sent[-1]["embed"].description


# ── Going Back ────────────────────────────────────────────────────────────────

async def test_back_opens_the_viewers_own_profile(
    bot:       FakeBot,
    user:      FakeUser,
    make_page: PageFactory,
    store:     Catalog,
    catalog:   dict,
) -> None:
    """
    The page navigates rather than rendering a profile itself.

    The profile is reached by cog name, so the wishlist holds no
    profile-rendering code and does not import the extension that does.
    """
    card = store.card(catalog["charizard"].id)
    view = await make_page(card, [catalog["charizard_prints"][1].id])

    profile = FakeProfile()
    bot.cogs["profile"] = profile

    await view.on_back(FakeInteraction(bot, user))

    assert profile.opened == [(user, True)]


async def test_back_without_a_profile_loaded_leaves_the_page_up(
    bot:       FakeBot,
    user:      FakeUser,
    make_page: PageFactory,
    store:     Catalog,
    catalog:   dict,
) -> None:
    """
    `bot.cogs` is empty here, which is a bot the profile failed to load
    into. The click is answered so Discord does not report it as
    failed, and nothing replaces the page.
    """
    card = store.card(catalog["charizard"].id)
    view = await make_page(card, [catalog["charizard_prints"][1].id])

    clicking = FakeInteraction(bot, user)
    await view.on_back(clicking)

    assert clicking.response.deferred is True
    assert clicking.sent == []
    assert clicking.response.edited is None
