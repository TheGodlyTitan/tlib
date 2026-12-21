"""
The economy panel: how much of each currency players hold.

One SUM per currency, and the panel's whole job is to show a currency
inflating. A currency missing from the result is a currency nobody is
watching, so every member of the enum has to appear whether or not
anybody holds any.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import Currency

from tests.database.helpers import persist
from tests.database.factories import (
    build_balance,
    build_player,
)

if TYPE_CHECKING:
    from api.analytics import GameAnalyticsService
    from database.types import AsyncSession


async def test_every_currency_appears_even_at_zero(
    service: GameAnalyticsService,
) -> None:
    stats = await service.economy_stats()

    assert set(stats.circulation) == set(Currency)
    assert set(stats.circulation.values()) == {0}


async def test_a_currency_totals_across_every_player(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    """
    Circulation is the economy-wide figure, so a total scoped to one
    player would read as a healthy economy no matter how much had been
    minted.
    """
    one, two = build_player(), build_player()
    await persist(session, one, two)
    await persist(
        session,
        build_balance(one.id, currency=Currency.COIN, balance=400),
        build_balance(two.id, currency=Currency.COIN, balance=350),
    )

    stats = await service.economy_stats()

    assert stats.circulation[Currency.COIN] == 750


async def test_each_currency_totals_only_its_own_rows(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    """
    One player holding three currencies is three rows in one table, so
    a total that forgot to filter on the currency would report the
    player's whole wallet under every heading.
    """
    player = build_player()
    await persist(session, player)
    await persist(
        session,
        build_balance(player.id, currency=Currency.COIN, balance=100),
        build_balance(player.id, currency=Currency.GOLD, balance=20),
        build_balance(player.id, currency=Currency.SHINEDUST, balance=7),
    )

    circulation = (await service.economy_stats()).circulation

    assert circulation[Currency.COIN]      == 100
    assert circulation[Currency.GOLD]      == 20
    assert circulation[Currency.SHINEDUST] == 7
    assert circulation[Currency.SHOP_TICKET] == 0
