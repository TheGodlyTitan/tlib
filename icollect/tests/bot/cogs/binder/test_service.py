from __future__ import annotations
from typing import TYPE_CHECKING

from tests.database.factories import build_player
from tests.database.helpers import persist

if TYPE_CHECKING:
    from database.models import Player
    from database.types import AsyncSession
    from api.accounts import AccountService
    from api.collection import CollectionService


# ── Availability ──────────────────────────────────────────────────────────────

async def test_load_returns_empty_holdings_for_an_unregistered_id(
    service: CollectionService,
) -> None:
    holdings = await service.load(700_404)

    assert holdings.is_empty
    assert holdings.copy_total == 0


async def test_load_returns_a_registered_players_collection(
    service:  CollectionService,
    make_copy,
    player:   Player,
) -> None:
    await make_copy("solo")
    await make_copy("trio")

    holdings = await service.load(player.id)

    assert not holdings.is_empty
    assert holdings.copy_total == 2
    assert holdings.card_total == 2


async def test_load_hides_the_collection_of_a_banned_player(
    service:  CollectionService,
    accounts: AccountService,
    make_copy,
    player:   Player,
) -> None:
    """
    A banned player's binder reads as empty, not as their collection.

    The copies are still in the table and come back on an unban. Every
    non-ACTIVE status is answered the same way, so nothing a player can
    run tells them which of the three a target is in.
    """
    await make_copy("solo")
    await accounts.ban(player.id, banned_by=1, reason="cheating")

    holdings = await service.load(player.id)

    assert holdings.is_empty


async def test_load_hides_the_collection_of_a_deleted_player(
    service:  CollectionService,
    accounts: AccountService,
    make_copy,
    player:   Player,
) -> None:
    await make_copy("solo")
    await accounts.unregister(player.id)

    holdings = await service.load(player.id)

    assert holdings.is_empty


# ── Scoping ───────────────────────────────────────────────────────────────────

async def test_load_reads_only_the_named_players_copies(
    service: CollectionService,
    make_copy,
    player:  Player,
    session: AsyncSession,
) -> None:
    stranger = build_player()
    await persist(session, stranger)

    await make_copy("solo")
    await make_copy("trio", player_id=stranger.id)
    await make_copy("jungle", player_id=stranger.id)

    mine = await service.load(player.id)

    assert mine.copy_total == 1
    assert mine.card_total == 1
