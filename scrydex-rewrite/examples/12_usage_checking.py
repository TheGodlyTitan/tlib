"""Check the plan and the credits left. Reading usage costs nothing.

Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` first.
"""
from __future__ import annotations
import asyncio

from scrydex import Feature, Scrydex


async def main() -> None:
    async with Scrydex() as client:
        usage = await client.account.get_usage()
        print(f"plan: {usage.plan}")
        print(f"used: {usage.total_credits_consumed} of {usage.monthly_credits}")
        print(f"left: {usage.credits_remaining}")
        print(f"over: {usage.overage_credits_consumed}")
        print(f"period ends: {usage.period_end:%Y-%m-%d}")
        for day in usage.daily_usage:
            print(f"  {day.date}: {day.credits_consumed}")

        # Raises PlanAccessError, before any credit is spent.
        await client.require(Feature.POP_REPORTS)


if __name__ == "__main__":
    asyncio.run(main())
