from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)

import pytest
from sqlalchemy import event

from database.repositories import BalanceRepository
from api.economy import (
    TransactionService,
    transaction_buffer,
)
from lib.enums import (
    PaymentType,
    Currency,
)

from .conftest import (
    RECIPIENT,
    SENDER,
    ADMIN,
)

if TYPE_CHECKING:
    from collections.abc import (
        Sequence,
        Callable,
        Mapping,
    )
    from database.repositories import PaymentHistoryRepository
    from database.types import AsyncSession
    from api.economy import TransactionBuffer


# ── Player To Player ──────────────────────────────────────────────────────────

async def test_a_player_to_player_movement_buffers_two_entries(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.player_to_player(
        SENDER,
        RECIPIENT,
        type              = PaymentType.TRANSFER,
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 200,
    )
    await commit()

    assert buffer.pending == 2


async def test_the_sender_is_debited_and_the_recipient_credited(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.player_to_player(
        SENDER,
        RECIPIENT,
        type              = PaymentType.TRANSFER,
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 200,
    )
    await commit()

    sender, recipient = buffer.drain()

    assert sender.player_id       == SENDER
    assert sender.amount          == -200
    assert sender.balance         == 300
    assert sender.counterparty_id == RECIPIENT
    assert recipient.player_id       == RECIPIENT
    assert recipient.amount          == 200
    assert recipient.balance         == 200
    assert recipient.counterparty_id == SENDER


async def test_the_two_entries_of_one_movement_sum_to_zero(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    """
    A player-to-player movement creates no currency and destroys none.

    The invariant the signed `amount` exists to make checkable, and the
    one a fee would have to break deliberately rather than by accident.
    """
    await transactions.player_to_player(
        SENDER,
        RECIPIENT,
        type              = PaymentType.TRANSFER,
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 200,
    )
    await commit()

    assert sum(entry.amount for entry in buffer.drain()) == 0


async def test_both_entries_of_one_movement_share_its_time(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.player_to_player(
        SENDER,
        RECIPIENT,
        type              = PaymentType.TRANSFER,
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 200,
    )
    await commit()

    sender, recipient = buffer.drain()

    assert sender.paid_at == recipient.paid_at


# ── Player To System ──────────────────────────────────────────────────────────

async def test_a_player_to_system_movement_buffers_one_debit(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    # The system holds no balance, so there is nothing to credit.
    await transactions.player_to_system(
        SENDER,
        type      = PaymentType.PURCHASE,
        currency  = Currency.COIN,
        amount    = 50,
        balance   = 150,
        reference = "shop_item_1",
    )
    await commit()

    entries = buffer.drain()

    assert len(entries) == 1
    assert entries[0].player_id       == SENDER
    assert entries[0].amount          == -50
    assert entries[0].balance         == 150
    assert entries[0].reference       == "shop_item_1"
    assert entries[0].counterparty_id is None


async def test_a_player_to_system_movement_can_name_who_took_it(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.player_to_system(
        SENDER,
        type            = PaymentType.ADMIN_ADJUSTMENT,
        currency        = Currency.COIN,
        amount          = 50,
        balance         = 0,
        counterparty_id = ADMIN,
    )
    await commit()

    assert buffer.drain()[0].counterparty_id == ADMIN


# ── System To Player ──────────────────────────────────────────────────────────

async def test_a_system_to_player_movement_buffers_one_credit(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.system_to_player(
        RECIPIENT,
        type      = PaymentType.DRAW_REWARD,
        currency  = Currency.COIN,
        amount    = 25,
        balance   = 25,
        reference = "base2-1",
    )
    await commit()

    entries = buffer.drain()

    assert len(entries) == 1
    assert entries[0].player_id == RECIPIENT
    assert entries[0].amount    == 25
    assert entries[0].reference == "base2-1"


# ── The Amount Is A Magnitude ─────────────────────────────────────────────────

@pytest.mark.parametrize("amount", [0, -1], ids=["zero", "negative"])
async def test_a_player_to_player_amount_must_be_positive(
    transactions: TransactionService,
    amount:       int,
) -> None:
    """
    A zero would poison the batch it landed in.

    `payment_history` rejects it at the database, so one buffered zero
    would fail the whole insert and then fail every retry of it. The
    direction a movement went is the method, never the sign.
    """
    with pytest.raises(ValueError):
        await transactions.player_to_player(
            SENDER,
            RECIPIENT,
            type              = PaymentType.TRANSFER,
            currency          = Currency.COIN,
            amount            = amount,
            sender_balance    = 0,
            recipient_balance = 0,
        )


@pytest.mark.parametrize("amount", [0, -1], ids=["zero", "negative"])
async def test_a_player_to_system_amount_must_be_positive(
    transactions: TransactionService,
    amount:       int,
) -> None:
    with pytest.raises(ValueError):
        await transactions.player_to_system(
            SENDER,
            type     = PaymentType.PURCHASE,
            currency = Currency.COIN,
            amount   = amount,
            balance  = 0,
        )


@pytest.mark.parametrize("amount", [0, -1], ids=["zero", "negative"])
async def test_a_system_to_player_amount_must_be_positive(
    transactions: TransactionService,
    amount:       int,
) -> None:
    with pytest.raises(ValueError):
        await transactions.system_to_player(
            SENDER,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = amount,
            balance  = 0,
        )


async def test_a_refused_amount_buffers_nothing(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    with pytest.raises(ValueError):
        await transactions.system_to_player(
            SENDER,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = 0,
            balance  = 0,
        )
    await commit()

    assert buffer.is_empty


# ── Buffered Versus Durable ───────────────────────────────────────────────────

async def test_a_buffered_movement_writes_no_row_yet(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 25,
        balance  = 25,
    )
    await commit()

    assert await payments.get_history() == []


async def test_a_durable_movement_writes_its_row_at_once(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
    buffer:       TransactionBuffer,
) -> None:
    # What an admin adjustment and a registration grant use: one
    # movement per player action, so there is nothing to amortise.
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.REGISTRATION,
        currency = Currency.COIN,
        amount   = 500,
        balance  = 500,
        durable  = True,
    )
    await commit()

    assert buffer.is_empty
    assert len(await payments.get_history()) == 1


async def test_a_durable_player_to_player_movement_writes_both_rows(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    await transactions.player_to_player(
        SENDER,
        RECIPIENT,
        type              = PaymentType.TRANSFER,
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 200,
        durable           = True,
    )
    await commit()

    assert len(await payments.get_history()) == 2


# ── Flushing ──────────────────────────────────────────────────────────────────

async def test_a_flush_writes_every_buffered_entry(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    for amount in (10, 20, 30):
        await transactions.system_to_player(
            RECIPIENT,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = amount,
            balance  = amount,
        )
    await commit()

    assert await transactions.flush() == 3
    assert len(await payments.get_history()) == 3


async def test_a_flush_empties_the_buffer(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = 10,
    )
    await commit()

    await transactions.flush()

    assert buffer.is_empty


async def test_a_flush_with_an_empty_buffer_writes_nothing(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    await commit()
    assert await transactions.flush() == 0
    assert await payments.get_history() == []


async def test_a_limited_flush_leaves_the_rest_buffered(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
    buffer:       TransactionBuffer,
) -> None:
    for amount in (10, 20, 30):
        await transactions.system_to_player(
            RECIPIENT,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = amount,
            balance  = amount,
        )
    await commit()

    assert await transactions.flush(limit=2) == 2
    assert buffer.pending == 1
    assert len(await payments.get_history()) == 2


async def test_a_written_row_keeps_the_time_of_the_movement(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    """
    `paid_at` is the movement, not the flush.

    The column's server default would date a whole batch to whenever
    the batch ran, which would leave the log recording when the bot
    writes rather than when players play.
    """
    before = datetime.now(UTC)
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = 10,
    )
    await commit()
    await transactions.flush()
    after = datetime.now(UTC)

    entry = (await payments.get_history())[0]

    assert before <= entry.paid_at <= after


async def test_a_hundred_movements_are_written_by_one_statement(
    commit:       Callable,
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
    session:      AsyncSession,
) -> None:
    """
    The reason the buffer exists.

    A hundred movements reach `payment_history` as one `insert` with a
    hundred parameter sets, which is what makes the design rate of a
    thousand a second affordable. The count comes from the session's
    own execute hook, because the saving is in the number of statements
    rather than in anything the rows themselves show.
    """
    statements = 0

    def count(_state) -> None:
        nonlocal statements
        statements += 1

    for amount in range(1, 101):
        await transactions.system_to_player(
            RECIPIENT,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = amount,
            balance  = amount,
        )

    await commit()

    event.listen(session.sync_session, "do_orm_execute", count)
    try:
        assert await transactions.flush() == 100
    finally:
        event.remove(session.sync_session, "do_orm_execute", count)

    assert statements == 1
    assert len(await payments.get_history()) == 100


# ── A Failed Flush ────────────────────────────────────────────────────────────

class _FailingPayments:
    """
    A payment repository whose batch write raises, standing in for the
    database being unreachable at flush time.
    """

    async def record_many(self, entries: Sequence[Mapping[str, object]]) -> int:
        raise RuntimeError("database is on fire")


async def test_a_failed_flush_hands_its_entries_back(
    commit:       Callable,
    transactions: TransactionService,
    buffer:       TransactionBuffer,
) -> None:
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = 10,
    )
    await commit()
    transactions._payments = _FailingPayments()

    with pytest.raises(RuntimeError):
        await transactions.flush()

    assert buffer.pending == 1


# ── The Shared Buffer By Default ──────────────────────────────────────────────

async def test_a_service_given_no_buffer_uses_the_shared_one(
    commit:  Callable,
    session: AsyncSession,
) -> None:
    # What every extension's service does: construct with a session and
    # nothing else, and land in the buffer one task drains.
    service = TransactionService(session)

    await service.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = 10,
    )
    await commit()

    assert transaction_buffer().pending == 1


# ── Staging Until The Commit ──────────────────────────────────────────────────

async def test_a_movement_reaches_the_buffer_only_on_commit(
    transactions: TransactionService,
    buffer:       TransactionBuffer,
    commit:       Callable,
) -> None:
    """
    A flush must not write a movement whose balance change rolled back.

    Appending straight to the buffer would mean a transfer whose commit
    failed still produced two `payment_history` rows, describing
    currency that went back where it came from.
    """
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = 10,
    )

    assert transactions.staged == 1
    assert buffer.is_empty

    await commit()

    assert transactions.staged == 0
    assert buffer.pending == 1


async def test_a_rolled_back_movement_is_dropped(
    transactions: TransactionService,
    buffer:       TransactionBuffer,
    session:      AsyncSession,
    player,
) -> None:
    """
    The credit goes back, and so does the entry describing it.

    The balance write is what makes this the real shape: a movement is
    only ever recorded because a balance moved, and it is that write
    which opens the transaction the rollback then undoes.
    """
    balance = await BalanceRepository(session).add_balance(
        RECIPIENT, Currency.COIN, 10,
    )
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.DRAW_REWARD,
        currency = Currency.COIN,
        amount   = 10,
        balance  = balance,
    )

    await session.rollback()

    assert transactions.staged == 0
    assert buffer.is_empty


async def test_a_durable_movement_does_not_wait_for_the_commit(
    transactions: TransactionService,
    payments:     PaymentHistoryRepository,
) -> None:
    # It is already on the caller's transaction, so there is nothing to
    # stage and nothing a commit would release.
    await transactions.system_to_player(
        RECIPIENT,
        type     = PaymentType.REGISTRATION,
        currency = Currency.COIN,
        amount   = 500,
        balance  = 500,
        durable  = True,
    )

    assert transactions.staged == 0
    assert len(await payments.get_history()) == 1
