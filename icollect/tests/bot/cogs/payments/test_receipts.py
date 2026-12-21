from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories import SettingRepository
from bot.embeds import PaymentReceivedEmbed
from api.payments import TransferResult
from lib.enums import (
    Currency,
    Setting,
)

from .conftest import (
    FakeIcons,
    FakeUser,
)

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.payments import PaymentsService


@pytest.fixture
def settings(session: AsyncSession) -> SettingRepository:
    """A `SettingRepository` over the test session, for turning the
    receipt off."""
    return SettingRepository(session)


@pytest.fixture
def icons() -> FakeIcons:
    """A `FakeIcons` standing in for the registry."""
    return FakeIcons()


@pytest.fixture
def payer() -> FakeUser:
    """The player named on the receipt."""
    return FakeUser(800_001, display_name="Payer")


# ── The Setting ───────────────────────────────────────────────────────────────

async def test_a_player_who_has_never_chosen_gets_a_receipt(
    service:   PaymentsService,
    recipient: int,
) -> None:
    assert await service.wants_receipt(recipient) is True


async def test_a_player_who_turned_receipts_off_gets_none(
    service:   PaymentsService,
    settings:  SettingRepository,
    recipient: int,
) -> None:
    await settings.set_setting(recipient, Setting.PAYMENT_RECEIPTS, False)

    assert await service.wants_receipt(recipient) is False


# ── The Receipt ───────────────────────────────────────────────────────────────

def test_the_receipt_reports_the_recipients_own_balance(
    icons: FakeIcons,
    payer: FakeUser,
) -> None:
    # The mirror of the sender's confirmation: the player reading this
    # is the one who was paid, so the balance on it is theirs.
    result = TransferResult(
        currency          = Currency.COIN,
        amount            = 200,
        sender_balance    = 300,
        recipient_balance = 999,
    )
    embed = PaymentReceivedEmbed(icons, payer, result)

    assert "999" in embed.description
    assert "300" not in embed.description


def test_the_receipt_names_the_sender_and_the_currency(
    icons: FakeIcons,
    payer: FakeUser,
) -> None:
    result = TransferResult(
        currency          = Currency.COIN,
        amount            = 1_500,
        sender_balance    = 0,
        recipient_balance = 1_500,
    )
    embed = PaymentReceivedEmbed(icons, payer, result)

    assert "Payer" in embed.description
    assert "Coin"  in embed.description
    assert "1,500" in embed.description
