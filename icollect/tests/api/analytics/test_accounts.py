"""
The accounts panel: the three states an account can be in.

Three counts over two tables, and the one worth pinning is that a ban
is counted against a Discord ID rather than against a row in `players`
— banning an ID that never registered is the normal case, not an edge
one, and a count that joined would report zero for it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from database.repositories import (
    PlayerRepository,
    BanRepository,
)

from tests.database.helpers import persist
from tests.database.factories import (
    build_player,
    build_ban,
)

if TYPE_CHECKING:
    from api.analytics import GameAnalyticsService
    from database.types import AsyncSession


async def test_an_empty_database_reports_zero_in_every_state(
    service: GameAnalyticsService,
) -> None:
    stats = await service.account_stats()

    assert (stats.players, stats.deleted, stats.banned) == (0, 0, 0)
    assert stats.total == 0


async def test_active_players_are_counted(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    await persist(session, build_player(), build_player(), build_player())

    stats = await service.account_stats()

    assert stats.players == 3
    assert stats.deleted == 0


async def test_a_soft_deleted_player_moves_out_of_the_active_count(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    """
    The two counts are over the same table either side of
    `deleted_at`, so a scope dropped from one of them double-counts the
    account the panel is meant to show as pending deletion.
    """
    staying = build_player()
    leaving = build_player()
    await persist(session, staying, leaving)
    await PlayerRepository(session).soft_delete(leaving.id)

    stats = await service.account_stats()

    assert stats.players == 1
    assert stats.deleted == 1
    assert stats.total == 2


async def test_a_ban_is_counted_against_an_id_that_never_registered(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    """
    `banned_players` carries no foreign key to `players` on purpose, so
    a pre-emptive ban has no account behind it. Counting the join would
    report the ban list as empty while it was holding people out.
    """
    await persist(session, build_ban())

    stats = await service.account_stats()

    assert stats.banned == 1
    assert stats.players == 0


async def test_banning_a_registered_player_leaves_them_active(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    """
    A ban is not a deletion: the account still exists, so it still
    counts as a player. The three figures overlap by design and the
    panel labels them accordingly.
    """
    player = build_player()
    await persist(session, player)
    await persist(session, build_ban(player.id))

    stats = await service.account_stats()

    assert (stats.players, stats.deleted, stats.banned) == (1, 0, 1)


async def test_lifting_a_ban_drops_it_from_the_count(
    service: GameAnalyticsService,
    session: AsyncSession,
) -> None:
    ban = build_ban()
    await persist(session, ban)
    await BanRepository(session).unban(ban.player_id)

    stats = await service.account_stats()

    assert stats.banned == 0
