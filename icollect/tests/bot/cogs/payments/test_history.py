from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.payments import PaymentsService
from bot.embeds import TransactionsEmbed
from lib.enums import (
    PaymentType,
    Currency,
)

from .conftest import (
    FakeIcons,
    FakeUser,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    from database.repositories import PaymentHistoryRepository


# The history a player reads back: which movements the service hands
# over, and how the table renders them. A test about a transfer goes
# through the buffer the way production does, so the flush is part of
# the action rather than a detail: nothing reaches `payment_history`
# without one.


@pytest.fixture
def icons() -> FakeIcons:
    """A `FakeIcons` standing in for the registry."""
    return FakeIcons()


@pytest.fixture
def viewer() -> FakeUser:
    """The player reading their own history."""
    return FakeUser(800_001, display_name="Viewer")


# ── Both Directions ───────────────────────────────────────────────────────────

async def test_history_reports_a_sent_payment_as_a_debit(
    service:            PaymentsService,
    fund:               Callable,
    flush_transactions: Callable[[], Awaitable[int]],
    sender:             int,
    recipient:          int,
) -> None:
    await fund(sender, 500)
    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )
    await flush_transactions()

    entries = await service.load_history(sender)

    assert len(entries)                 == 1
    assert entries[0].amount            == -200
    assert entries[0].counterparty_id   == recipient
    assert entries[0].type              is PaymentType.TRANSFER


async def test_history_reports_a_received_payment_as_a_credit(
    service:            PaymentsService,
    fund:               Callable,
    flush_transactions: Callable[[], Awaitable[int]],
    sender:             int,
    recipient:          int,
) -> None:
    await fund(sender, 500)
    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )
    await flush_transactions()

    entries = await service.load_history(recipient)

    assert len(entries)               == 1
    assert entries[0].amount          == 200
    assert entries[0].counterparty_id == sender


async def test_history_holds_both_sides_of_the_players_own_payments(
    service:            PaymentsService,
    fund:               Callable,
    flush_transactions: Callable[[], Awaitable[int]],
    sender:             int,
    recipient:          int,
) -> None:
    # One list, both directions: the sign separates what the player
    # sent from what they were sent, so neither needs its own query.
    await fund(sender, 500)
    await fund(recipient, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )
    await service.transfer(
        recipient,
        sender,
        currency = Currency.COIN,
        amount   = 50,
    )
    await flush_transactions()

    amounts = [entry.amount for entry in await service.load_history(sender)]

    assert sorted(amounts) == [-200, 50]


# ── Which Reasons Count ───────────────────────────────────────────────────────

async def test_history_leaves_out_what_the_game_paid(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    sender:    int,
) -> None:
    # A draw reward, a discard payout, a starting balance and an
    # admin's correction all moved currency without the player
    # agreeing a figure with anybody, so none of them is a
    # transaction.
    for reason in (
        PaymentType.DRAW_REWARD,
        PaymentType.CARD_DISCARD,
        PaymentType.REGISTRATION,
        PaymentType.ADMIN_ADJUSTMENT,
    ):
        await payments.record(
            player_id = sender,
            type      = reason,
            currency  = Currency.COIN,
            amount    = 10,
            balance   = 10,
        )

    assert await service.load_history(sender) == []


async def test_history_includes_a_purchase_from_the_bot(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    sender:    int,
) -> None:
    await payments.record(
        player_id = sender,
        type      = PaymentType.PURCHASE,
        currency  = Currency.COIN,
        amount    = -75,
        balance   = 25,
        reference = "item_booster",
    )

    entries = await service.load_history(sender)

    assert len(entries)    == 1
    assert entries[0].type is PaymentType.PURCHASE


# ── Scope And Order ───────────────────────────────────────────────────────────

async def test_history_is_scoped_to_the_player_reading_it(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    sender:    int,
    recipient: int,
) -> None:
    await payments.record(
        player_id       = recipient,
        type            = PaymentType.TRANSFER,
        currency        = Currency.COIN,
        amount          = 300,
        balance         = 300,
        counterparty_id = sender,
    )

    assert await service.load_history(sender) == []


async def test_history_comes_back_newest_first(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    sender:    int,
) -> None:
    for amount in (1, 2, 3):
        await payments.record(
            player_id = sender,
            type      = PaymentType.TRANSFER,
            currency  = Currency.COIN,
            amount    = amount,
            balance   = amount,
        )

    entries = await service.load_history(sender)

    assert [entry.amount for entry in entries] == [3, 2, 1]


async def test_history_stops_at_the_window(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    sender:    int,
) -> None:
    # The window is what keeps one invocation's read bounded however
    # long the player has been playing.
    window = PaymentsService.HISTORY_LIMIT

    for amount in range(1, window + 6):
        await payments.record(
            player_id = sender,
            type      = PaymentType.TRANSFER,
            currency  = Currency.COIN,
            amount    = amount,
            balance   = amount,
        )

    entries = await service.load_history(sender)

    assert len(entries)      == window
    assert entries[0].amount == window + 5


# ── The Table ─────────────────────────────────────────────────────────────────

async def test_the_table_signs_what_was_sent_and_what_was_received(
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    icons:     FakeIcons,
    viewer:    FakeUser,
    sender:    int,
    recipient: int,
) -> None:
    await payments.record(
        player_id       = sender,
        type            = PaymentType.TRANSFER,
        currency        = Currency.COIN,
        amount          = -200,
        balance         = 300,
        counterparty_id = recipient,
    )
    await payments.record(
        player_id       = sender,
        type            = PaymentType.TRANSFER,
        currency        = Currency.COIN,
        amount          = 50,
        balance         = 350,
        counterparty_id = recipient,
    )
    entries = await service.load_history(sender)

    embed = TransactionsEmbed(icons, viewer, entries, entries)

    assert "-200"            in embed.description
    assert "+50"             in embed.description
    assert f"<@{recipient}>" in embed.description
    assert "**Sent:** `1`"     in embed.description
    assert "**Received:** `1`" in embed.description


async def test_a_row_with_no_other_player_names_its_reason(
    service:  PaymentsService,
    payments: PaymentHistoryRepository,
    icons:    FakeIcons,
    viewer:   FakeUser,
    sender:   int,
) -> None:
    # A purchase has the bot on the far side, so there is no player to
    # mention and the reason stands in for one.
    await payments.record(
        player_id = sender,
        type      = PaymentType.PURCHASE,
        currency  = Currency.COIN,
        amount    = -75,
        balance   = 25,
    )
    entries = await service.load_history(sender)

    embed = TransactionsEmbed(icons, viewer, entries, entries)

    assert "Purchase" in embed.description
    assert "<@" not in embed.description.split("\n\n", 1)[1]


def test_an_empty_history_points_at_the_pay_command(
    icons:  FakeIcons,
    viewer: FakeUser,
) -> None:
    embed = TransactionsEmbed(icons, viewer, [], [])

    assert "/pay" in embed.description
