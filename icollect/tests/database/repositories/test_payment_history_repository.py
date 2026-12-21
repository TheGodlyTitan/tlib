from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError

from lib.enums import (
    PaymentType,
    Currency,
)

if TYPE_CHECKING:
    from database.repositories.history import PaymentHistoryRepository
    from database.models import Player


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_payment_log_declares_the_expected_tiers(
    payment_repo: PaymentHistoryRepository,
) -> None:
    # An AppendOnlyRepository: currency that moved cannot stop having
    # moved, so the mutation API is absent rather than present and
    # raising.
    assert payment_repo.ORDER_BY == ("id",)
    assert payment_repo.ORDER_DESC is True
    assert not hasattr(payment_repo, "update")
    assert not hasattr(payment_repo, "delete")
    assert not hasattr(payment_repo, "soft_delete")


# ── Writing ───────────────────────────────────────────────────────────────────

async def test_record_stores_every_field_it_was_given(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    entry = await payment_repo.record(
        player_id       = player.id,
        type            = PaymentType.PURCHASE,
        currency        = Currency.GOLD,
        amount          = -250,
        balance         = 750,
        counterparty_id = None,
        reference       = "item_booster_pack",
    )

    assert entry.player_id == player.id
    assert entry.type      is PaymentType.PURCHASE
    assert entry.currency  is Currency.GOLD
    assert entry.amount    == -250
    assert entry.balance   == 750
    assert entry.reference == "item_booster_pack"


async def test_record_defaults_the_optional_context_to_none(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    entry = await payment_repo.record(
        player_id = player.id,
        type      = PaymentType.REGISTRATION,
        currency  = Currency.COIN,
        amount    = 500,
        balance   = 500,
    )

    assert entry.counterparty_id is None
    assert entry.reference is None


async def test_a_negative_amount_is_stored_as_the_debit_it_is(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    # Direction lives in the sign, so nothing clamps or absolutes it on
    # the way in — a debit of 40 is -40 and reads back that way.
    entry = await payment_repo.record(
        player_id = player.id,
        type      = PaymentType.TRANSFER,
        currency  = Currency.COIN,
        amount    = -40,
        balance   = 60,
    )

    assert entry.amount == -40


async def test_a_zero_amount_is_rejected(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    # `ck_payment_history_amount_nonzero`. A log records that something
    # happened, and a balance moving by nothing did not.
    with pytest.raises(IntegrityError):
        await payment_repo.record(
            player_id = player.id,
            type      = PaymentType.DRAW_REWARD,
            currency  = Currency.COIN,
            amount    = 0,
            balance   = 100,
        )


async def test_paid_at_is_set_without_being_passed(
    payment_repo: PaymentHistoryRepository,
    session,
    player:       Player,
) -> None:
    entry = await payment_repo.record(
        player_id = player.id,
        type      = PaymentType.DRAW_REWARD,
        currency  = Currency.COIN,
        amount    = 12,
        balance   = 12,
    )
    await session.refresh(entry)

    assert entry.paid_at is not None


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_history_comes_back_newest_first(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    for amount in (1, 2, 3):
        await payment_repo.record(
            player_id = player.id,
            type      = PaymentType.DRAW_REWARD,
            currency  = Currency.COIN,
            amount    = amount,
            balance   = amount,
        )

    entries = await payment_repo.get_history(player_id=player.id)

    assert [entry.amount for entry in entries] == [3, 2, 1]


async def test_history_scopes_to_one_player(
    payment_repo: PaymentHistoryRepository,
    make_player,
) -> None:
    mine   = await make_player()
    theirs = await make_player()

    for owner in (mine, theirs):
        await payment_repo.record(
            player_id = owner.id,
            type      = PaymentType.TRANSFER,
            currency  = Currency.COIN,
            amount    = 100,
            balance   = 100,
        )

    entries = await payment_repo.get_history(player_id=mine.id)

    assert [entry.player_id for entry in entries] == [mine.id]


async def test_history_filters_by_type(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    for kind in (PaymentType.DRAW_REWARD, PaymentType.PURCHASE):
        await payment_repo.record(
            player_id = player.id,
            type      = kind,
            currency  = Currency.COIN,
            amount    = 10,
            balance   = 10,
        )

    entries = await payment_repo.get_history(type=PaymentType.PURCHASE)

    assert [entry.type for entry in entries] == [PaymentType.PURCHASE]


async def test_history_filters_by_currency(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    for currency in (Currency.COIN, Currency.SHINEDUST):
        await payment_repo.record(
            player_id = player.id,
            type      = PaymentType.DRAW_REWARD,
            currency  = currency,
            amount    = 10,
            balance   = 10,
        )

    entries = await payment_repo.get_history(currency=Currency.SHINEDUST)

    assert [entry.currency for entry in entries] == [Currency.SHINEDUST]


async def test_history_combines_its_filters(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    wanted = (PaymentType.TRANSFER, Currency.GOLD)

    for kind in (PaymentType.TRANSFER, PaymentType.PURCHASE):
        for currency in (Currency.GOLD, Currency.COIN):
            await payment_repo.record(
                player_id = player.id,
                type      = kind,
                currency  = currency,
                amount    = 5,
                balance   = 5,
            )

    entries = await payment_repo.get_history(
        player_id = player.id,
        type      = PaymentType.TRANSFER,
        currency  = Currency.GOLD,
    )

    assert [(entry.type, entry.currency) for entry in entries] == [wanted]


async def test_history_is_empty_for_a_player_who_has_moved_nothing(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    assert await payment_repo.get_history(player_id=player.id) == []


async def test_history_limit_takes_the_newest(
    payment_repo: PaymentHistoryRepository,
    player:       Player,
) -> None:
    for amount in (1, 2, 3, 4):
        await payment_repo.record(
            player_id = player.id,
            type      = PaymentType.DRAW_REWARD,
            currency  = Currency.COIN,
            amount    = amount,
            balance   = amount,
        )

    entries = await payment_repo.get_history(player_id=player.id, limit=2)

    assert [entry.amount for entry in entries] == [4, 3]


# ── Survival ──────────────────────────────────────────────────────────────────

async def test_a_row_survives_its_player_being_deleted(
    payment_repo: PaymentHistoryRepository,
    session,
    player:       Player,
) -> None:
    """
    The log holds no foreign key, so a hard-deleted player leaves its
    rows behind.

    This is the property `HistoryLog` exists for and the one a later
    refactor is most likely to undo by adding a `ForeignKey` for
    convenience: the row would then be deleted by cascade, and the
    record of where a player's currency went would disappear with them.
    """
    await payment_repo.record(
        player_id = player.id,
        type      = PaymentType.TRANSFER,
        currency  = Currency.COIN,
        amount    = -100,
        balance   = 0,
    )

    await session.delete(player)
    await session.flush()

    entries = await payment_repo.get_history(player_id=player.id)

    assert len(entries) == 1
