from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories import LevelRepository

from api.accounts import (
    RestoreRequiredError,
    AccountBannedError,
    NotRegisteredError,
)
from api.payments import (
    RecipientDeclinesPaymentsError,
    CurrencyNotTransferableError,
    RecipientUnavailableError,
    InsufficientFundsError,
    SenderLevelTooLowError,
    AmountOutOfRangeError,
    PaymentThrottledError,
    SelfPaymentError,
)
from api.leveling import xp_for_next_level
from database.repositories import SettingRepository
from lib.enums import (
    PaymentType,
    Currency,
    Setting,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from database.repositories import (
        PaymentHistoryRepository,
        BalanceRepository,
    )
    from api.accounts import AccountService
    from api.payments import PaymentsService
    from database.types import AsyncSession
    from api.economy import TransactionBuffer


# ── A Completed Transfer ──────────────────────────────────────────────────────

async def test_transfer_moves_the_amount_between_the_two_balances(
    service:   PaymentsService,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )

    assert await balances.get_balance(sender, Currency.COIN)    == 300
    assert await balances.get_balance(recipient, Currency.COIN) == 200


async def test_transfer_returns_both_resulting_balances(
    service:   PaymentsService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)

    result = await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )

    assert result.amount            == 200
    assert result.currency          is Currency.COIN
    assert result.sender_balance    == 300
    assert result.recipient_balance == 200


async def test_a_transfer_to_a_player_holding_nothing_creates_their_row(
    service:   PaymentsService,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    # The recipient has never held a coin, so the credit is an upsert
    # that creates the row rather than finding one at zero.
    await fund(sender, 50)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 50,
    )

    assert await balances.count_for(recipient) == 1


async def test_a_sender_may_send_their_whole_balance(
    service:   PaymentsService,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    # The debit's guard is `balance >= amount`, so sending exactly the
    # balance is allowed and leaves zero, not a refusal.
    await fund(sender, 300)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 300,
    )

    assert await balances.get_balance(sender, Currency.COIN) == 0


# ── The Log ───────────────────────────────────────────────────────────────────

async def test_a_transfer_buffers_both_entries_and_writes_neither(
    commit:    Callable,
    service:   PaymentsService,
    payments:  PaymentHistoryRepository,
    buffer:    TransactionBuffer,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )
    await commit()

    assert buffer.pending == 2
    assert await payments.get_history() == []


async def test_flushing_writes_one_row_for_each_side(
    flush_transactions: Callable,
    service:            PaymentsService,
    payments:           PaymentHistoryRepository,
    fund:               Callable,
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
    assert await flush_transactions() == 2

    assert len(await payments.get_history(player_id=sender))    == 1
    assert len(await payments.get_history(player_id=recipient)) == 1


async def test_the_senders_row_is_the_negative_of_the_amount(
    flush_transactions: Callable,
    service:            PaymentsService,
    payments:           PaymentHistoryRepository,
    fund:               Callable,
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

    entry = (await payments.get_history(player_id=sender))[0]

    assert entry.type     is PaymentType.TRANSFER
    assert entry.amount   == -200
    assert entry.balance  == 300
    assert entry.counterparty_id == recipient


async def test_the_recipients_row_is_the_positive_of_the_amount(
    flush_transactions: Callable,
    service:            PaymentsService,
    payments:           PaymentHistoryRepository,
    fund:               Callable,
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

    entry = (await payments.get_history(player_id=recipient))[0]

    assert entry.type     is PaymentType.TRANSFER
    assert entry.amount   == 200
    assert entry.balance  == 200
    assert entry.counterparty_id == sender


async def test_the_two_rows_sum_to_zero(
    flush_transactions: Callable,
    service:            PaymentsService,
    payments:           PaymentHistoryRepository,
    fund:               Callable,
    sender:             int,
    recipient:          int,
) -> None:
    """
    A transfer creates no currency and destroys none.

    The invariant the signed `amount` exists to make checkable, and the
    one a fee would have to break deliberately rather than by accident:
    summing every `TRANSFER` row in a currency must come to zero.
    """
    await fund(sender, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )
    await flush_transactions()

    entries = await payments.get_history(type=PaymentType.TRANSFER)

    assert len(entries) == 2
    assert sum(entry.amount for entry in entries) == 0


# ── Refusals ──────────────────────────────────────────────────────────────────

async def test_paying_yourself_is_refused(
    service: PaymentsService,
    fund:    Callable,
    sender:  int,
) -> None:
    await fund(sender, 500)

    with pytest.raises(SelfPaymentError):
        await service.transfer(
            sender,
            sender,
            currency = Currency.COIN,
            amount   = 200,
        )


async def test_an_untransferable_currency_is_refused(
    service:   PaymentsService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500, Currency.GOLD)

    with pytest.raises(CurrencyNotTransferableError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.GOLD,
            amount   = 200,
        )

    assert caught.value.currency is Currency.GOLD
    assert caught.value.allowed  == (Currency.COIN,)


async def test_a_currency_added_to_the_list_becomes_sendable(
    make_service: Callable,
    balances:     BalanceRepository,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    # The whitelist is the only thing standing between a currency and a
    # transfer, so widening it in config is the whole change.
    await fund(sender, 500, Currency.GOLD)
    service = make_service(transferable=[Currency.COIN, Currency.GOLD])

    await service.transfer(
        sender,
        recipient,
        currency = Currency.GOLD,
        amount   = 200,
    )

    assert await balances.get_balance(recipient, Currency.GOLD) == 200


async def test_an_amount_below_the_minimum_is_refused(
    make_service: Callable,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    await fund(sender, 500)
    service = make_service(min_amount=50, max_amount=100)

    with pytest.raises(AmountOutOfRangeError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 49,
        )

    assert caught.value.is_under is True


async def test_an_amount_above_the_maximum_is_refused(
    make_service: Callable,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    await fund(sender, 500)
    service = make_service(min_amount=50, max_amount=100)

    with pytest.raises(AmountOutOfRangeError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 101,
        )

    assert caught.value.is_under is False


async def test_both_bounds_are_inclusive(
    make_service: Callable,
    balances:     BalanceRepository,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    await fund(sender, 500)
    service = make_service(min_amount=50, max_amount=100)

    await service.transfer(
        sender, recipient, currency=Currency.COIN, amount=50,
    )
    await service.transfer(
        sender, recipient, currency=Currency.COIN, amount=100,
    )

    assert await balances.get_balance(recipient, Currency.COIN) == 150


async def test_an_unregistered_recipient_is_refused(
    service: PaymentsService,
    fund:    Callable,
    sender:  int,
) -> None:
    await fund(sender, 500)

    with pytest.raises(RecipientUnavailableError) as caught:
        await service.transfer(
            sender,
            999_999,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert caught.value.recipient_id == 999_999


async def test_a_deleted_recipient_is_refused(
    service:   PaymentsService,
    accounts:  AccountService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)
    await accounts.unregister(recipient)

    with pytest.raises(RecipientUnavailableError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )


async def test_a_banned_recipient_is_refused(
    service:   PaymentsService,
    accounts:  AccountService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)
    await accounts.ban(recipient, reason="testing", banned_by=sender)

    with pytest.raises(RecipientUnavailableError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )


async def test_a_recipient_who_declines_payments_is_refused(
    service:   PaymentsService,
    session:   AsyncSession,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    """
    Their choice, and the sender is told so.

    Unlike every other refusal about the recipient, this one names
    what is wrong: a sender who heard only that the transfer failed
    would try again.
    """
    await fund(sender, 500)
    await SettingRepository(session).set_setting(
        recipient, Setting.ACCEPT_PAYMENTS, False,
    )

    with pytest.raises(RecipientDeclinesPaymentsError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert caught.value.recipient_id == recipient


async def test_a_declining_recipient_is_paid_nothing(
    service:   PaymentsService,
    session:   AsyncSession,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    # The guard runs ahead of both balance writes, so a refusal here
    # leaves the sender's funds where they were.
    await fund(sender, 500)
    await SettingRepository(session).set_setting(
        recipient, Setting.ACCEPT_PAYMENTS, False,
    )

    with pytest.raises(RecipientDeclinesPaymentsError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert await balances.get_balance(sender, Currency.COIN) == 500
    assert await balances.get_balance(recipient, Currency.COIN) == 0


async def test_a_sender_who_cannot_cover_it_is_refused(
    service:   PaymentsService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 100)

    with pytest.raises(InsufficientFundsError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert caught.value.held      == 100
    assert caught.value.shortfall == 100


async def test_a_sender_holding_no_row_at_all_is_refused(
    service:   PaymentsService,
    sender:    int,
    recipient: int,
) -> None:
    # A missing balance row and a zero balance are the same statement,
    # so this is the insufficient-funds case rather than a crash.
    with pytest.raises(InsufficientFundsError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert caught.value.held == 0


async def test_a_banned_sender_is_refused(
    service:   PaymentsService,
    accounts:  AccountService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    """
    The sender's status is re-read inside the service, not trusted from
    the command's check.

    `/pay` is already behind `is_registered`, so this can only happen if
    the ban lands between that check and the write — which is exactly
    the window the re-read exists to close, and the one a refactor that
    drops it would reopen silently.
    """
    await fund(sender, 500)
    await accounts.ban(sender, reason="testing", banned_by=recipient)

    with pytest.raises(AccountBannedError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )


async def test_a_deleted_sender_is_refused(
    service:   PaymentsService,
    accounts:  AccountService,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 500)
    await accounts.unregister(sender)

    with pytest.raises(RestoreRequiredError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )


async def test_an_unregistered_sender_is_refused(
    service:   PaymentsService,
    recipient: int,
) -> None:
    with pytest.raises(NotRegisteredError):
        await service.transfer(
            999_998,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )


# ── The Level Gate ────────────────────────────────────────────────────────────

def xp_for(level: int) -> int:
    """
    Total XP that puts a player exactly at the start of `level`.

    Summed off the real curve rather than written as a figure, so
    retuning `xp_for_next_level` moves these tests with it instead of
    leaving them about a level the sender no longer holds.

    Parameters
    ----------
    level : `int`
        The level to reach.

    Returns
    -------
    `int`
        The total XP needed.
    """
    return sum(xp_for_next_level(step) for step in range(1, level))


async def test_a_sender_below_the_configured_level_is_refused(
    make_service: Callable,
    session:      AsyncSession,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    service = make_service(min_level=5)
    await fund(sender, 500)
    await LevelRepository(session).add_xp(sender, xp_for(4))

    with pytest.raises(SenderLevelTooLowError) as caught:
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert caught.value.level    == 4
    assert caught.value.required == 5


async def test_a_sender_on_the_configured_level_may_send(
    make_service: Callable,
    session:      AsyncSession,
    balances:     BalanceRepository,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    service = make_service(min_level=5)
    await fund(sender, 500)
    await LevelRepository(session).add_xp(sender, xp_for(5))

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 200,
    )

    assert await balances.get_balance(recipient, Currency.COIN) == 200


async def test_the_level_gate_runs_before_the_debit(
    make_service: Callable,
    balances:     BalanceRepository,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    service = make_service(min_level=5)
    await fund(sender, 500)

    with pytest.raises(SenderLevelTooLowError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert await balances.get_balance(sender, Currency.COIN) == 500


# ── Spam Windows ──────────────────────────────────────────────────────────────

async def test_a_second_payment_inside_the_window_is_refused(
    make_service: Callable,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    service = make_service(
        cooldowns = {"global_seconds": 120, "player_seconds": 300},
    )
    await fund(sender, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 100,
    )

    with pytest.raises(PaymentThrottledError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 100,
        )


async def test_a_refused_payment_does_not_start_a_window(
    make_service: Callable,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    """
    A player who gets a refusal can correct it and send straight away.

    The windows exist to limit payments that moved currency. Counting a
    typo against the sender would charge them two minutes for a form
    they never completed.
    """
    service = make_service(
        cooldowns = {"global_seconds": 120, "player_seconds": 300},
    )
    await fund(sender, 500)

    with pytest.raises(InsufficientFundsError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 600,
        )

    result = await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 100,
    )

    assert result.amount == 100


async def test_a_throttled_payment_moves_nothing(
    make_service: Callable,
    balances:     BalanceRepository,
    fund:         Callable,
    sender:       int,
    recipient:    int,
) -> None:
    service = make_service(
        cooldowns = {"global_seconds": 120, "player_seconds": 300},
    )
    await fund(sender, 500)

    await service.transfer(
        sender,
        recipient,
        currency = Currency.COIN,
        amount   = 100,
    )

    with pytest.raises(PaymentThrottledError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 100,
        )

    assert await balances.get_balance(sender, Currency.COIN)    == 400
    assert await balances.get_balance(recipient, Currency.COIN) == 100


# ── Nothing Moves On A Refusal ────────────────────────────────────────────────

async def test_a_refused_transfer_buffers_no_log_entry(
    flush_transactions: Callable,
    service:            PaymentsService,
    payments:           PaymentHistoryRepository,
    buffer:             TransactionBuffer,
    fund:               Callable,
    sender:             int,
    recipient:          int,
) -> None:
    await fund(sender, 100)

    with pytest.raises(InsufficientFundsError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert buffer.pending == 0
    assert await flush_transactions() == 0
    assert await payments.get_history() == []


async def test_a_refused_transfer_leaves_the_balance_alone(
    service:   PaymentsService,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
    recipient: int,
) -> None:
    await fund(sender, 100)

    with pytest.raises(InsufficientFundsError):
        await service.transfer(
            sender,
            recipient,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert await balances.get_balance(sender, Currency.COIN)    == 100
    assert await balances.get_balance(recipient, Currency.COIN) == 0


async def test_a_recipient_refusal_happens_before_the_debit(
    service:   PaymentsService,
    balances:  BalanceRepository,
    fund:      Callable,
    sender:    int,
) -> None:
    # The guard order matters: a debit taken before the recipient was
    # checked would need a compensating credit to undo, and the service
    # has none.
    await fund(sender, 500)

    with pytest.raises(RecipientUnavailableError):
        await service.transfer(
            sender,
            999_999,
            currency = Currency.COIN,
            amount   = 200,
        )

    assert await balances.get_balance(sender, Currency.COIN) == 500
