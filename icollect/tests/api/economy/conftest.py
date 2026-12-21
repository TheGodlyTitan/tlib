from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)

import pytest
import pytest_asyncio

from database.repositories import PaymentHistoryRepository
from api.economy import (
    TransactionService,
    TransactionBuffer,
    TransactionEntry,
    EconomyConfig,
)
from lib.enums import (
    PaymentType,
    Currency,
)

from tests.database.factories import build_player
from tests.database.helpers import persist

if TYPE_CHECKING:
    from typing import (
        Callable,
        Any,
    )
    from database.models import Player
    from database.types import AsyncSession


# The economy suite runs the real service against the real schema on
# in-memory SQLite, through the `engine` and `session` fixtures in the
# root conftest. Nothing is faked except, in `test_service.py`, a
# repository whose batch write raises: a database that refuses a write
# is the one state a real one will not hold still in.
#
# Every service here is built on a buffer of its own rather than on the
# process-wide one, so a test states exactly what is buffered. The
# shared buffer has its own test in `test_buffer.py`.


SENDER    = 600_001
RECIPIENT = 600_002
ADMIN     = 600_003


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides) -> EconomyConfig:
    """
    Build an `EconomyConfig`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `EconomyConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "flush_seconds": 1.0,
        "max_batch":     5_000,
        "max_entries":   100_000,
    }
    return EconomyConfig.model_validate(fields | overrides)


@pytest.fixture
def config() -> EconomyConfig:
    """The shipped economy settings."""
    return build_config()


# ── The Buffer ────────────────────────────────────────────────────────────────

@pytest.fixture
def buffer() -> TransactionBuffer:
    """A buffer of this test's own, with the default bound."""
    return TransactionBuffer()


@pytest.fixture
def make_entry() -> Callable[..., TransactionEntry]:
    """
    Build a `TransactionEntry`, overriding what a test names.

    The buffer does not read any field, so the default is one credit
    and tests that care about ordering override `amount` to tell their
    entries apart.
    """
    def make(**overrides) -> TransactionEntry:
        fields: dict[str, Any] = {
            "player_id":       SENDER,
            "type":            PaymentType.DRAW_REWARD,
            "currency":        Currency.COIN,
            "amount":          10,
            "balance":         10,
            "counterparty_id": None,
            "reference":       None,
            "paid_at":         datetime.now(UTC),
        }
        return TransactionEntry(**(fields | overrides))
    return make


# ── Services ──────────────────────────────────────────────────────────────────

@pytest.fixture
def payments(session: AsyncSession) -> PaymentHistoryRepository:
    """A `PaymentHistoryRepository` over the test session, for reading back."""
    return PaymentHistoryRepository(session)


@pytest.fixture
def transactions(
    session: AsyncSession,
    buffer:  TransactionBuffer,
) -> TransactionService:
    """A `TransactionService` on this test's own buffer."""
    return TransactionService(session, buffer=buffer)


# ── Players ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def player(session: AsyncSession) -> Player:
    """
    A persisted player, keyed on `RECIPIENT`.

    Only the rollback test needs one: a balance row has a foreign key
    to `players`, and that balance write is what opens the transaction
    the rollback then undoes.
    """
    row = build_player(id=RECIPIENT)
    await persist(session, row)
    return row
