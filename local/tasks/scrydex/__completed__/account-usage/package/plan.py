from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum


__all__ = (
    "PlanFeature",
    "AccountPlan",
)


class PlanFeature(StrEnum):
    """
    A capability a plan either includes or does not.

    The value is the API's own name for the thing, so a feature and the
    ``include`` or endpoint it gates read the same.
    """

    RAW_PRICES		= "raw_prices"
    GRADED_PRICES	= "graded_prices"
    POP_REPORTS		= "pop_reports"
    PRICE_TRENDS	= "price_trends"
    PRICE_HISTORY	= "price_history"
    IMAGE_ANALYSIS	= "image_analysis"

    @property
    def required_plan(self) -> AccountPlan:
        """
        The cheapest plan that includes this feature.

        "Cheapest" is by monthly allowance, not declaration order, so
        reordering the members of `AccountPlan` cannot change the answer.
        """
        return min(plan for plan in AccountPlan if plan.has(self))


class AccountPlan(StrEnum):
    """
    A Scrydex subscription tier.

    Each member carries its own allowance and features, so a change to
    the tiers is a change to that tier's line and nothing else.

    Plans order by monthly allowance, so ``plan >= AccountPlan.GROWTH``
    reads as "at least Growth". Comparison with a plain `str` is not
    ordered by tier.

    Attributes
    ----------
    monthly_credits : `int`
        The plan's included credits per month, which Enterprise treats
        as a floor rather than a cap.
    features : `frozenset` [`PlanFeature`]
        Every feature this plan reaches.
    """

    monthly_credits: int
    features: frozenset[PlanFeature]

    def __new__(
        cls,
        value: str,
        monthly_credits: int,
        features: Iterable[PlanFeature],
    ) -> AccountPlan:
        member = str.__new__(cls, value)
        member._value_ = value
        member.monthly_credits = monthly_credits
        member.features = frozenset(features)
        return member

    STARTER			= "starter", 5_000, {PlanFeature.RAW_PRICES}
    GROWTH			= "growth", 50_000, PlanFeature
    PROFESSIONAL	= "professional", 250_000, PlanFeature
    ENTERPRISE		= "enterprise", 1_000_000, PlanFeature

    # str already defines every rich comparison, so each one is
    # overridden here; functools.total_ordering would leave str's in place.
    def __lt__(self, other: object) -> bool:
        if not isinstance(other, AccountPlan):
            return NotImplemented
        return self.monthly_credits < other.monthly_credits

    def __le__(self, other: object) -> bool:
        if not isinstance(other, AccountPlan):
            return NotImplemented
        return self.monthly_credits <= other.monthly_credits

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, AccountPlan):
            return NotImplemented
        return self.monthly_credits > other.monthly_credits

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, AccountPlan):
            return NotImplemented
        return self.monthly_credits >= other.monthly_credits

    def has(self, feature: PlanFeature) -> bool:
        """
        Return whether this plan reaches the given feature.

        Parameters
        ----------
        feature : `PlanFeature`
            The feature to test.

        Returns
        -------
        `bool`
            Whether the plan includes it.
        """
        return feature in self.features

    @classmethod
    def from_credits(cls, credits: int) -> AccountPlan | None:
        """
        Return the plan with this monthly allowance.

        Parameters
        ----------
        credits : `int`
            The account's monthly credit allowance. Anything at or above
            the Enterprise allowance is Enterprise.

        Returns
        -------
        `AccountPlan` | `None`
            The plan, or `None` for an allowance the SDK does not
            recognise. `None` rather than a nearest match, because
            gating on a guess would refuse calls the account can make.
        """
        if credits >= cls.ENTERPRISE.monthly_credits:
            return cls.ENTERPRISE
        return next(
            (plan for plan in cls if plan.monthly_credits == credits), None
        )