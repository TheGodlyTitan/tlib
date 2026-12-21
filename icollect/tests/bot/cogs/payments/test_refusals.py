from __future__ import annotations

import pytest

from api.accounts import AccountStatus
from bot.embeds import resolve_error_embed
from api.payments import (
    RecipientDeclinesPaymentsError,
    CurrencyNotTransferableError,
    RecipientUnavailableError,
    InsufficientFundsError,
    AmountNotANumberError,
    AmountOutOfRangeError,
    PaymentThrottledError,
    SelfPaymentError,
)
from bot.embeds import PaymentSentEmbed
from api.payments import TransferResult
from lib.enums import Currency

from .conftest import (
    FakeIcons,
    FakeUser,
)


@pytest.fixture
def icons() -> FakeIcons:
    """A `FakeIcons` standing in for the registry."""
    return FakeIcons()


@pytest.fixture
def recipient() -> FakeUser:
    """The player a refused transfer was aimed at."""
    return FakeUser(800_002)


SENDER = FakeUser(800_001, display_name="Sender")


def resolve_payment_embed(
    error:     Exception,
    icons:     FakeIcons,
    recipient: FakeUser,
):
    """
    The one resolver, called the way `/pay`'s submit calls it.

    `SENDER` stands in for the invoker, which every refusal below
    ignores: a payment refusal names the recipient or nobody, and the
    account refusals that word themselves about the sender are pinned
    in `bot/test_error_resolver.py` instead.
    """
    return resolve_error_embed(
        error,
        icons,
        SENDER,
        recipient = recipient,
    )


# ── Every Refusal Resolves ────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "error",
    [
        SelfPaymentError(),
        CurrencyNotTransferableError(Currency.GOLD, [Currency.COIN]),
        AmountNotANumberError("lots"),
        AmountOutOfRangeError(5, 10, 100),
        AmountOutOfRangeError(500, 10, 100),
        PaymentThrottledError(30.0, per_player=False),
        PaymentThrottledError(240.0, per_player=True),
        RecipientUnavailableError(800_002, AccountStatus.NONE),
        RecipientDeclinesPaymentsError(800_002),
        InsufficientFundsError(Currency.COIN, 200, 100),
    ],
    ids = [
        "self",
        "currency",
        "not-a-number",
        "under",
        "over",
        "throttled-global",
        "throttled-player",
        "recipient",
        "declined",
        "funds",
    ],
)
def test_every_refusal_has_an_embed(
    error,
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    """
    No `PaymentError` falls through the resolver to a generic reply.

    Parametrised over all of them rather than asserting per-case
    wording: the thing worth pinning is that adding an error without a
    `case` turns a refusal into "something went wrong", and the submit
    logs a None rather than hiding it.
    """
    assert resolve_payment_embed(error, icons, recipient) is not None


# ── What Each Refusal Says ────────────────────────────────────────────────────

def test_the_currency_refusal_names_what_can_be_sent(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    error = CurrencyNotTransferableError(
        Currency.SHOP_TICKET, [Currency.COIN, Currency.GOLD],
    )
    embed = resolve_payment_embed(error, icons, recipient)

    assert "Shop Ticket" in embed.description
    assert "Coin" in embed.description
    assert "Gold" in embed.description


def test_the_range_refusal_distinguishes_the_two_ends(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    too_small = AmountOutOfRangeError(5, 10, 100)
    too_large = AmountOutOfRangeError(500, 10, 100)

    under = resolve_payment_embed(too_small, icons, recipient)
    over  = resolve_payment_embed(too_large, icons, recipient)

    assert "too small" in under.description
    assert "too large" in over.description


def test_the_range_refusal_states_the_whole_range(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    error = AmountOutOfRangeError(5, 10, 100_000)
    embed = resolve_payment_embed(error, icons, recipient)

    assert "10" in embed.description
    assert "100,000" in embed.description


def test_the_funds_refusal_states_the_shortfall_and_the_holding(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    error = InsufficientFundsError(Currency.COIN, 200, 75)
    embed = resolve_payment_embed(error, icons, recipient)

    assert "125" in embed.description
    assert "75"  in embed.description


def test_the_recipient_refusal_names_the_other_player(
    icons: FakeIcons,
) -> None:
    # Worded about the recipient, which is the whole reason this error
    # exists rather than reusing the accounts one: `NotRegisteredEmbed`
    # would tell the sender that *they* have no account.
    recipient = FakeUser(800_002, display_name="Ash")
    error     = RecipientUnavailableError(800_002, AccountStatus.NONE)
    embed     = resolve_payment_embed(error, icons, recipient)

    assert "Ash" in embed.description


def test_the_declined_refusal_points_at_the_setting(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    # The one refusal about the recipient that says what is wrong, so
    # it is also the one that can say where it is changed.
    error = RecipientDeclinesPaymentsError(800_002)
    embed = resolve_payment_embed(error, icons, recipient)

    assert "/settings" in embed.description


def test_the_number_refusal_quotes_what_was_typed(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    error = AmountNotANumberError("one hundred")
    embed = resolve_payment_embed(error, icons, recipient)

    assert "one hundred" in embed.description


def test_the_number_refusal_strips_backticks_out_of_the_quote(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    # The refusal quotes the figure inside a code span, which a
    # backtick of the player's own would close early.
    error = AmountNotANumberError("`**oops**`")
    embed = resolve_payment_embed(error, icons, recipient)

    assert "`" not in error.typed
    assert "**oops**" in embed.description


def test_the_throttle_refusal_distinguishes_the_two_windows(
    icons: FakeIcons,
) -> None:
    recipient = FakeUser(800_002, display_name="Ash")
    globally  = PaymentThrottledError(30.0, per_player=False)
    per_pair  = PaymentThrottledError(240.0, per_player=True)

    anyone = resolve_payment_embed(globally, icons, recipient)
    again  = resolve_payment_embed(per_pair, icons, recipient)

    assert "anyone" in anyone.description
    assert "Ash"    in again.description


def test_the_throttle_refusal_states_the_seconds_left(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    error = PaymentThrottledError(94.6, per_player=False)
    embed = resolve_payment_embed(error, icons, recipient)

    assert "95s" in embed.description


# ── The Sender's Confirmation ─────────────────────────────────────────────────

def test_the_confirmation_reports_the_senders_own_balance(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    # The sender's, never the recipient's: what the other player now
    # holds is their business.
    result = TransferResult(
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 999,
    )
    embed = PaymentSentEmbed(icons, recipient, result)

    assert "300" in embed.description
    assert "999" not in embed.description


def test_the_confirmation_names_the_recipient_and_currency(
    icons:     FakeIcons,
    recipient: FakeUser,
) -> None:
    result = TransferResult(
        currency          = Currency.COIN,
        amount            = 1_500,
        sender_balance    = 0,
        recipient_balance = 1_500,
    )
    embed = PaymentSentEmbed(icons, recipient, result)

    assert "Recipient" in embed.description
    assert "Coin"      in embed.description
    assert "1,500"     in embed.description
