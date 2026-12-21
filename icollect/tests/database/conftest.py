from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from .helpers import persist
from .factories import (
    build_submission,
    build_expansion,
    build_balance,
    build_pokedex,
    build_series,
    build_player,
    build_rarity,
    build_level,
    build_print,
    build_pity,
    build_wish,
    build_copy,
    build_card,
    build_ban,
    build_set,
)

if TYPE_CHECKING:
    from typing import Protocol
    from database.types import AsyncSession
    from database.models import (
        GradingSubmission,
        WishlistEntry,
        PlayerBalance,
        ExpansionRow,
        BannedPlayer,
        PlayerLevel,
        PlayerPity,
        SeriesRow,
        SetRarity,
        PrintRow,
        CardCopy,
        CardRow,
        SetRow,
        Player,
    )

    class Make[T](Protocol):
        """
        An async row factory bound to the test's session: builds a row
        from the matching `build_*` factory, persists it, returns it.
        """
        async def __call__(self, **overrides) -> T: ...


# ── Row Makers ────────────────────────────────────────────────────────────────
#
# One maker per entity. Each persists the row it builds and fills in its
# parent's foreign key from the single-row fixture below, so a test only
# ever spells out the columns the assertion actually turns on:
#
#     vintage = await make_series(era=SeriesEra.VINTAGE)
#     modern  = await make_series(era=SeriesEra.MODERN)
#
# That replaces the old per-file `alpha`/`bravo` pair: the distinguishing
# value now lives at the call site instead of in a fixture two hundred
# lines away.

@pytest.fixture
def make_series(session: AsyncSession) -> Make[SeriesRow]:
    """
    Build and persist a SeriesRow. Each call gets a distinct ID and
    name.
    """
    async def make(**overrides) -> SeriesRow:
        row = build_series(**overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_expansion(
    session: AsyncSession,
    series:  SeriesRow,
) -> Make[ExpansionRow]:
    """
    Build and persist an ExpansionRow. Defaults to the `series`
    fixture as parent; pass `series_id=` for any other.
    """
    async def make(**overrides) -> ExpansionRow:
        row = build_expansion(overrides.pop("series_id", series.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_set(
    session:   AsyncSession,
    expansion: ExpansionRow,
) -> Make[SetRow]:
    """
    Build and persist a SetRow. Defaults to the `expansion`
    fixture as parent; pass `expansion_id=` for any other.
    """
    async def make(**overrides) -> SetRow:
        row = build_set(overrides.pop("expansion_id", expansion.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_rarity(
    session: AsyncSession,
    set_:    SetRow,
) -> Make[SetRarity]:
    """
    Build and persist a SetRarity. Defaults to the `set_` fixture as
    parent; pass `set_id=` for any other.
    """
    async def make(**overrides) -> SetRarity:
        row = build_rarity(overrides.pop("set_id", set_.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_card(
    session: AsyncSession,
    set_:    SetRow,
) -> Make[CardRow]:
    """
    Build and persist a CardRow. Defaults to the `set_` fixture as parent;
    pass `set_id=` for any other.
    """
    async def make(**overrides) -> CardRow:
        row = build_card(overrides.pop("set_id", set_.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_pokedex(session: AsyncSession, make_card: Make[CardRow]):
    """
    Build and persist a PokedexNumber.

    Unlike the hierarchy makers above this one creates its parent
    lazily, and only when no `card_id=` is given. A Pokedex number is
    almost always attached to a card the test already named, and an
    eagerly created parent would show up as a stray row in any
    assertion that compares exact sets of cards.
    """
    async def make(number: int = 1, **overrides):
        card_id = overrides.pop("card_id", None)
        if card_id is None:
            card_id = (await make_card()).id
        row = build_pokedex(card_id, number, **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_print(session: AsyncSession, card: CardRow) -> Make[PrintRow]:
    """
    Build and persist a PrintRow. Defaults to the `card` fixture as
    parent; pass `card_id=` for any other.

    With no overrides this is the card's primary print. Pass `variant=`
    for a variant print — the ID is suffixed automatically.
    """
    async def make(**overrides) -> PrintRow:
        row = build_print(overrides.pop("card_id", card.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_player(session: AsyncSession) -> Make[Player]:
    """
    Build and persist a Player.
    """
    async def make(**overrides) -> Player:
        row = build_player(**overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_copy(session: AsyncSession, make_player: Make[Player]) -> Make[CardCopy]:
    """
    Build and persist a CardCopy against a given print.

    A copy is the only row that can hold a RESTRICT against a print, so
    this exists to exercise PrintRepository's protected delete path. The
    owning player is created on demand unless `player_id=` is given.
    """
    async def make(print_: PrintRow, **overrides) -> CardCopy:
        player_id = overrides.pop("player_id", None)
        if player_id is None:
            player_id = (await make_player()).id
        row = build_copy(print_.id, print_.card_id, player_id, **overrides)
        await persist(session, row)
        return row
    return make


# ── Content Chain ─────────────────────────────────────────────────────────────
#
# series -> expansion -> set -> card -> print, one row each. A test that
# needs a parent to hang something off asks for the level it cares about
# and gets everything above it for free.

@pytest_asyncio.fixture
async def series(make_series: Make[SeriesRow]) -> SeriesRow:
    """
    A single persisted SeriesRow — the root of the content chain.
    """
    return await make_series()


@pytest_asyncio.fixture
async def expansion(make_expansion: Make[ExpansionRow]) -> ExpansionRow:
    """
    A single persisted ExpansionRow belonging to `series`.
    """
    return await make_expansion()


@pytest_asyncio.fixture
async def set_(make_set: Make[SetRow]) -> SetRow:
    """
    A single persisted SetRow belonging to `expansion`.
    """
    return await make_set()


@pytest_asyncio.fixture
async def rarity(make_rarity: Make[SetRarity]) -> SetRarity:
    """
    A single persisted SetRarity belonging to `set_`.
    """
    return await make_rarity()


@pytest_asyncio.fixture
async def card(make_card: Make[CardRow]) -> CardRow:
    """
    A single persisted CardRow belonging to `set_`.
    """
    return await make_card()


@pytest_asyncio.fixture
async def player(make_player: Make[Player]) -> Player:
    """
    A single persisted Player, to own copies.
    """
    return await make_player()


@pytest_asyncio.fixture
async def print_(make_print: Make[PrintRow]) -> PrintRow:
    """
    A single persisted PrintRow — the primary print of `card`.
    """
    return await make_print()


# ── Player State ──────────────────────────────────────────────────────────────
#
# Levels, balances and pity counters all hang off a player rather than off
# the content chain, so each defaults its parent to the `player` fixture.
# A ban is the exception: `banned_players` has no foreign key to `players`,
# so `make_ban` takes an ID and invents one rather than requiring a
# persisted player — which is the case that proves the independence.

@pytest.fixture
def make_level(
    session: AsyncSession,
    player:  Player,
) -> Make[PlayerLevel]:
    """
    Build and persist a PlayerLevel. Defaults to the `player` fixture as
    parent; pass `player_id=` for any other.
    """
    async def make(**overrides) -> PlayerLevel:
        row = build_level(overrides.pop("player_id", player.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_balance(
    session: AsyncSession,
    player:  Player,
) -> Make[PlayerBalance]:
    """
    Build and persist a PlayerBalance. Defaults to the `player` fixture as
    parent; pass `player_id=` for any other.

    (player_id, currency) is the primary key, so two balances for one
    player must differ in `currency=`.
    """
    async def make(**overrides) -> PlayerBalance:
        row = build_balance(overrides.pop("player_id", player.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_pity(
    session: AsyncSession,
    player:  Player,
) -> Make[PlayerPity]:
    """
    Build and persist a PlayerPity. Defaults to the `player` fixture as
    parent; pass `player_id=` for any other.
    """
    async def make(**overrides) -> PlayerPity:
        row = build_pity(overrides.pop("player_id", player.id), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_wish(
    session: AsyncSession,
    player:  Player,
    print_:  PrintRow,
) -> Make[WishlistEntry]:
    """
    Build and persist a WishlistEntry. Defaults to the `player` and
    `print_` fixtures; pass `player_id=` or `print_id=` for any other.

    Both halves of the key default, unlike every other player-state
    maker, because a wish names two parents rather than one.
    """
    async def make(**overrides) -> WishlistEntry:
        row = build_wish(
            overrides.pop("player_id", player.id),
            overrides.pop("print_id", print_.id),
            **overrides,
        )
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_ban(session: AsyncSession) -> Make[BannedPlayer]:
    """
    Build and persist a BannedPlayer.

    Invents its own Discord ID unless given one, and never creates a
    player — a ban is deliberately independent of the account it was
    issued against.
    """
    async def make(**overrides) -> BannedPlayer:
        row = build_ban(overrides.pop("player_id", None), **overrides)
        await persist(session, row)
        return row
    return make


@pytest.fixture
def make_submission(
    session: AsyncSession,
    player:  Player,
) -> Make[GradingSubmission]:
    """
    Build and persist a GradingSubmission against a given copy.

    Takes the copy positionally, the way `make_copy` takes a print: a
    submission names one copy, and the print it records is that copy's
    own. Defaults to the `player` fixture as owner; pass `player_id=`
    for any other.

    The built row is live and has already finished, which is the state
    most reads turn on. Pass `finishes_at=` to put it back in the
    future, or `status=` to resolve it.
    """
    async def make(copy: CardCopy, **overrides) -> GradingSubmission:
        row = build_submission(
            overrides.pop("player_id", player.id),
            copy.id,
            overrides.pop("print_id", copy.print_id),
            **overrides,
        )
        await persist(session, row)
        return row
    return make
