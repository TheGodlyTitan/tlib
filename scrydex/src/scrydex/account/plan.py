"""The Scrydex plans, and which features each one reaches.

The SDK derives the plan rather than asking for it: the usage endpoint
gives the account's monthly allowance for free, and the allowance names
the plan. What that buys is the distinction the payload cannot make. A
card served without population reports is a plan refusal on one tier
and a card nobody has graded on another, and only the plan tells them
apart.

``docs/usage.md`` holds the allowances and the feature gating.
`Plan.from_credits` answers `None` for an allowance this table does not
recognise, and a client that reads one refuses to start, an unknown plan
gating nothing. Such an account names its plan in the config instead.
"""
from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Feature",
    "Plan",
)


class Feature(StrEnum):
    """A capability a plan either includes or does not.

    The value is the API's own name for the thing, so a feature and the
    ``include`` or endpoint it gates read the same.
    """

    RAW_PRICES     = "raw_prices"
    GRADED_PRICES  = "graded_prices"
    POP_REPORTS    = "pop_reports"
    PRICE_TRENDS   = "price_trends"
    PRICE_HISTORY  = "price_history"
    IMAGE_ANALYSIS = "image_analysis"

    @property
    def required_plan(self) -> Plan:
        """Return the cheapest plan that includes this feature."""
        return next(plan for plan in Plan if self in plan.features)


class Plan(StrEnum):
    """A Scrydex subscription tier, identified by its monthly allowance.

    All four are mapped, so a change to the tiers is a change to
    `FEATURES` and `CREDITS` and nothing else.
    """

    STARTER      = "starter"
    GROWTH       = "growth"
    PROFESSIONAL = "professional"
    ENTERPRISE   = "enterprise"

    @property
    def monthly_credits(self) -> int:
        """Return the included monthly credits.

        Enterprise credits represent a minimum allowance.
        """
        return CREDITS[self]

    @property
    def features(self) -> frozenset[Feature]:
        """Return the features included in the plan."""
        return FEATURES[self]

    def has(self, feature: Feature) -> bool:
        """Return whether this plan reaches the given feature.

        Parameters
        ----------
        feature : `Feature`
            The feature to test.

        Returns
        -------
        `bool`
            Whether the plan includes it.
        """
        return feature in self.features

    @classmethod
    def from_credits(cls, credits: int) -> Plan | None:
        """Return the plan with this monthly allowance.

        Parameters
        ----------
        credits : `int`
            The account's monthly credit allowance. Anything at or above
            the Enterprise allowance is Enterprise.

        Returns
        -------
        `Plan` | `None`
            The plan, or `None` for an allowance the SDK does not
            recognise. `None` rather than a nearest match, because
            gating on a guess would refuse calls the account can make.
        """
        if credits >= CREDITS[cls.ENTERPRISE]:
            return cls.ENTERPRISE
        return next(
            (plan for plan in cls if CREDITS[plan] == credits),
            None,
        )


EVERY = frozenset(Feature)

CREDITS: dict[Plan, int] = {
    Plan.STARTER:        5_000,
    Plan.GROWTH:        50_000,
    Plan.PROFESSIONAL: 250_000,
    Plan.ENTERPRISE: 1_000_000,
}

FEATURES: dict[Plan, frozenset[Feature]] = {
    Plan.STARTER:      frozenset({Feature.RAW_PRICES}),
    Plan.GROWTH:       EVERY,
    Plan.PROFESSIONAL: EVERY,
    Plan.ENTERPRISE:   EVERY,
}
