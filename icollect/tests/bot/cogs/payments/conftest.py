from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from database.repositories import (
    PaymentHistoryRepository,
    BalanceRepository,
)
from api.accounts import AccountService
from api.payments import (
    PaymentThrottle,
    PaymentsService,
)
from api.payments import PaymentsAPIConfig
from api.economy import transaction_buffer
from lib.enums import Currency

if TYPE_CHECKING:
    from typing import (
        Callable,
        Any,
    )
    from database.types import AsyncSession
    from api.economy import TransactionBuffer


# The payments suite runs the real service against the real schema on
# in-memory SQLite, through the `engine` and `session` fixtures in the
# root conftest. Nothing here is faked: the subject is four writes that
# have to agree with each other — two balances and two log rows — and a
# faked repository would assert only that the service called it.
#
# No test here goes through the cog, so there is no interaction to fake.
# `test_refusals.py` keeps the two small stand-ins it needs — an icon
# registry and a user with a display name — in its own module, because
# nothing else reads them.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> PaymentsAPIConfig:
    """
    Build a `PaymentsAPIConfig`, overriding the fields a test names.

    The default is one transferable currency and a wide range, so a
    test that cares about neither can ignore both. A test about the
    bounds narrows them at its own call site.

    Both cooldowns default to zero, which removes them. Every test
    about something else sends freely, and the throttle tests state the
    windows they are about.

    `min_level` defaults to 1, which every registered player is on, for
    the same reason: a test about the bounds should not also be a test
    about the level gate. The level tests raise it.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `PaymentsAPIConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "transferable": [Currency.COIN],
        "min_amount":   10,
        "max_amount":   100_000,
        "min_level":    1,
        "cooldowns":    {"global_seconds": 0, "player_seconds": 0},
    }
    return PaymentsAPIConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> PaymentsAPIConfig:
    """
    Coin-only, bounded 10 to 100,000, no windows, open from level 1.
    """
    return build_config()


# ── Services ──────────────────────────────────────────────────────────────────

@pytest.fixture
def accounts(session: AsyncSession) -> AccountService:
    """
    An uncached `AccountService`, for registering and banning.

    Uncached on purpose: the suite asserts on what the database holds,
    not on what a previous assertion cached.
    """
    return AccountService(session)


@pytest.fixture
def balances(session: AsyncSession) -> BalanceRepository:
    """A `BalanceRepository` over the test session, for funding a sender."""
    return BalanceRepository(session)


@pytest.fixture
def payments(session: AsyncSession) -> PaymentHistoryRepository:
    """A `PaymentHistoryRepository` over the test session, for reading back."""
    return PaymentHistoryRepository(session)


@pytest.fixture
def throttle(config: PaymentsAPIConfig) -> PaymentThrottle:
    """A `PaymentThrottle` on the default config, so no window applies."""
    return PaymentThrottle(config.cooldowns)


@pytest.fixture
def buffer() -> TransactionBuffer:
    """
    The shared transaction buffer a transfer's log entries land in.

    The process-wide one, as production uses, emptied around every test
    by `_reset_transaction_buffer` in the root conftest.
    """
    return transaction_buffer()


@pytest.fixture
def service(
    session:  AsyncSession,
    config:   PaymentsAPIConfig,
    throttle: PaymentThrottle,
) -> PaymentsService:
    """A `PaymentsService` on the default config."""
    return PaymentsService(
        session,
        transferable = config.transferable,
        min_amount   = config.min_amount,
        max_amount   = config.max_amount,
        min_level    = config.min_level,
        throttle     = throttle,
    )


@pytest.fixture
def make_service(session: AsyncSession) -> Callable[..., PaymentsService]:
    """
    Build a `PaymentsService` on a config of the test's choosing.

    What the currency, bounds and throttle tests use: the refusal
    depends on the config rather than on the players, so each states
    its own rather than reaching for a second fixture. Each service
    gets its own throttle, so a test wanting two payments to share a
    window must make both through one service.
    """
    def make(**overrides) -> PaymentsService:
        config = build_config(**overrides)
        return PaymentsService(
            session,
            transferable = config.transferable,
            min_amount   = config.min_amount,
            max_amount   = config.max_amount,
            min_level    = config.min_level,
            throttle     = PaymentThrottle(config.cooldowns),
        )
    return make


# ── Players ───────────────────────────────────────────────────────────────────
#
# Registered through `AccountService` rather than built as rows, because
# `PaymentsService` reads an account *status* for both sides and a bare
# player row is not the same thing as a registered account.

SENDER_ID    = 800_001
RECIPIENT_ID = 800_002


@pytest_asyncio.fixture
async def sender(accounts: AccountService) -> int:
    """A registered player with no balance. Returns their ID."""
    await accounts.register(SENDER_ID, {})
    return SENDER_ID


@pytest_asyncio.fixture
async def recipient(accounts: AccountService) -> int:
    """A second registered player, to be paid. Returns their ID."""
    await accounts.register(RECIPIENT_ID, {})
    return RECIPIENT_ID


@pytest.fixture
def fund(balances: BalanceRepository) -> Callable[..., Any]:
    """
    Credit a player, so a transfer has something to move.

    Goes through the repository rather than the service, so funding a
    sender does not itself write the payment rows a test is about to
    count.
    """
    async def credit(
        player_id: int,
        amount:    int,
        currency:  Currency = Currency.COIN,
    ) -> int:
        return await balances.add_balance(player_id, currency, amount)
    return credit


# ── Discord Stand-Ins ─────────────────────────────────────────────────────────
#
# Two stand-ins for things the embeds only read attributes off: the icon
# registry, which needs its config loaded to answer for real, and a
# Discord user, which needs a gateway. Neither has behaviour these
# embeds depend on. Each module names its own fixture over them, because
# a user is a recipient in one and a sender in another.

class FakeIcons:
    """
    Stands in for `IconRegistry`.

    Returns a recognisable placeholder for anything asked for, so an
    embed renders without the registry having loaded.
    """

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_currency(self, currency: Currency) -> str:
        return f":{currency.value}:"


class FakeAvatar:
    """Stands in for `discord.Asset` — embeds only read `.url`."""

    def __init__(self, url: str) -> None:
        self.url = url


class FakeUser:
    """
    Stands in for `discord.User`.

    The embeds read `display_name`, and the transaction table also
    reads the avatar it thumbnails with.
    """

    def __init__(self, id: int, display_name: str = "Recipient") -> None:
        self.id             = id
        self.display_name   = display_name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")
