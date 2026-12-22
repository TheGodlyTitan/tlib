"""Credits: the report, the plan table, feature gating and budgets.

Cost: 0 credits. The local report performs no I/O, and the plan and feature
tables are pure data that live in the SDK.

Read this one before you write anything that loops.

    python examples/04_usage_and_budgets.py
"""

from __future__ import annotations

import asyncio

from scrydex_v1 import Feature, Plan, Scrydex, errors

CARD = "me2-125"


async def main(client: Scrydex) -> None:
    # Reads that come from the cache are counted as cache hits, not
    # requests, which is what makes the report worth reading.
    await client.pokemon.cards.get(CARD)
    await client.pokemon.cards.get(CARD)

    # Synchronous, free, no I/O, and no credential appears in it.
    print(client.usage_report())

    print("\nplans, as this release records them:")
    for plan in Plan:
        allowance = plan.monthly_credits
        rate = plan.overage_rate
        print(
            f"  {plan.value:<13}"
            f"{'negotiated' if allowance is None else format(allowance, ',')}"
            f"{'' if rate is None else f'   ${rate}/credit over'}"
        )
    print("  These figures live in the SDK, so they are wrong from the")
    print("  moment Scrydex changes them. Check the website if it matters.")

    print("\nfeatures, and the lowest plan that includes each:")
    for feature in Feature:
        print(f"  {feature.value:<21}{feature.required_plan.value}")

    # Which is why there is no price_history resource: the endpoint needs
    # Growth, this SDK was built on Starter, and a feature that could not
    # be captured or tested is not one it ships.
    print(f"\nprice_history needs {Feature.PRICE_HISTORY.required_plan.value}")
    print(f"  resource present: {hasattr(client.pokemon, 'price_history')}")


async def budgets() -> None:
    """A budget, and the refusal it produces. **Builds its own client.**

    Not called by main(). Entering the context synchronises usage, which is
    a request — free, but a request.
    """
    # The SDK stops at max_credits. Set it at or just below the credit cap
    # on your Scrydex account, which is the ceiling that actually binds.
    async with Scrydex(max_credits=500) as client:
        try:
            await client.pokemon.cards.fetch(CARD)
        except errors.UsageLimitError as exc:
            # Nothing was sent and nothing was spent. This is the good
            # failure.
            print(f"refused: {exc}")
            print(f"  cost {exc.cost}, available {exc.available}, limit {exc.limit}")
        except errors.FeatureUnavailableError as exc:
            print(f"plan: have {exc.plan}, need {exc.required_plan}")

    # Spending past the plan's included allowance, deliberately.
    async with Scrydex(allow_overage=True, max_credits=5_000):
        pass


async def account_figures() -> None:
    """The account's own figures. **This sends a request.** Free, but a request.

    Not called by main(). Never served from a cache — a stale answer about
    your budget is worse than no answer.
    """
    async with Scrydex() as client:
        info = await client.usage()
        print(f"consumed   {info.total_credits_consumed:,}")
        print(f"remaining  {info.credits_remaining:,}")
        plan = Plan.from_allowance(info.allowance)
        print(f"allowance  {info.allowance:,}  -> {plan}")
        print(f"period     {info.period_start.date()} to {info.period_end.date()}")
        for day in info.daily_usage[-7:]:
            print(f"  {day.date}  {day.credits_consumed:,}")


async def _run() -> None:
    async with Scrydex() as client:
        await main(client)


if __name__ == "__main__":
    asyncio.run(_run())
