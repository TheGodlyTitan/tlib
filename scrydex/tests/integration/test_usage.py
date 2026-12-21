"""Live account validation without spending credits."""
from __future__ import annotations

import pytest

from scrydex.account import (
    AccountUsage,
    Plan,
)


pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.mark.credits(0)
async def test_the_account_reads_its_own_usage_for_nothing(scrydex, ledger):
    """Check the plan, billing period and balances in a single request."""
    before = ledger.requests

    usage = await scrydex.account.get_usage()

    assert isinstance(usage, AccountUsage)
    # Account balances can change between runs.
    assert usage.total_credits_consumed >= 0
    assert usage.credits_remaining >= 0
    assert usage.monthly_credits > 0
    assert isinstance(usage.plan, Plan)
    # The period is the account's own window, not a calendar month.
    assert usage.period_start < usage.period_end
    assert all(day.credits_consumed >= 0 for day in usage.daily_usage)

    assert ledger.requests == before + 1
