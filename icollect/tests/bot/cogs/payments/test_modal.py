from __future__ import annotations

import pytest

from api.payments import AmountNotANumberError
from bot.ui import (
    PaymentModal,
    parse_amount,
)
from lib.enums import Currency

from .test_refusals import (
    FakeIcons,
    FakeUser,
)


BOUNDS = (100, 1_000_000)


async def _noop(interaction, currency, typed) -> None:
    """A submit callback the form tests never reach."""


@pytest.fixture
def icons() -> FakeIcons:
    """A `FakeIcons` standing in for the registry."""
    return FakeIcons()


def build_modal(*transferable: Currency) -> PaymentModal:
    """
    Build a `PaymentModal` offering the currencies named.

    Parameters
    ----------
    *transferable : `Currency`
        The currencies config allows, in order. Defaults to coins and
        gold, which is what `pay.yml` ships.

    Returns
    -------
    `PaymentModal`
        The form, built as `/pay` builds it.
    """
    return PaymentModal(
        icons        = FakeIcons(),
        recipient    = FakeUser(800_002, display_name="Ash"),
        transferable = list(transferable) or [Currency.COIN, Currency.GOLD],
        bounds       = BOUNDS,
        on_submit    = _noop,
    )


# ── Reading The Amount ────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("100",       100),
        ("  2500  ",  2500),
        ("1,000",     1000),
        ("1 000 000", 1000000),
    ],
    ids = ["plain", "padded", "comma", "spaced"],
)
def test_a_typed_amount_parses(typed: str, expected: int) -> None:
    # Separators are stripped because a text input shows no hint that
    # they are unwelcome, and players type them.
    assert parse_amount(typed) == expected


@pytest.mark.parametrize(
    "typed",
    ["", "   ", "lots", "100.5", "1e6", "100 coins"],
    ids = ["empty", "blank", "words", "decimal", "exponent", "suffixed"],
)
def test_an_unparseable_amount_is_refused(typed: str) -> None:
    with pytest.raises(AmountNotANumberError):
        parse_amount(typed)


def test_a_negative_amount_parses_and_is_left_to_the_service() -> None:
    """
    `-500` is a number, and out of range rather than malformed.

    Parsing it means the player reads the range they missed instead of
    being told the minus sign is not a digit.
    """
    assert parse_amount("-500") == -500


# ── The Form ──────────────────────────────────────────────────────────────────

def test_the_form_offers_only_the_transferable_currencies() -> None:
    modal   = build_modal(Currency.COIN, Currency.GOLD)
    options = modal.currency.component.options

    assert [option.value for option in options] == ["coin", "gold"]


def test_the_form_opens_on_coins() -> None:
    modal   = build_modal(Currency.GOLD, Currency.COIN)
    default = [
        option.value
        for option in modal.currency.component.options
        if option.default
    ]

    assert default == ["coin"]


def test_the_form_opens_on_the_first_currency_when_coins_cannot_move() -> None:
    # Opening on nothing would cost the common case a click for no
    # reason, so the fallback is whatever config lists first.
    modal   = build_modal(Currency.GOLD)
    default = [
        option.value
        for option in modal.currency.component.options
        if option.default
    ]

    assert default == ["gold"]


def test_the_form_states_the_configured_range() -> None:
    modal = build_modal()

    assert modal.amount.description == "Between 100 and 1,000,000."


def test_the_form_names_the_recipient_in_its_title() -> None:
    modal = build_modal()

    assert modal.title == "Pay Ash"
