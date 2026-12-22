"""The plan table and the feature matrix. docs/reference/usage.md owns both.

Pure data: nothing here performs I/O, and the only import from the package
is ``errors``. Recorded 2026-11-10 from the Scrydex pricing page, and known
to drift when Scrydex changes it — which is the maintenance cost D-11's
derivation exists to limit, not to remove.
"""

from __future__ import annotations

from enum import StrEnum

from ..errors import ConfigError

__all__ = ("Feature", "Plan")


class Feature(StrEnum):
    """The seven rows of usage.md's feature-gating table.

    The first two belong to every plan. They are members anyway, so a
    resource that needs raw prices can say so and read the same as one that
    needs graded prices — a feature nobody is missing still describes what
    the endpoint needs.
    """

    ALL_TCGS = "all_tcgs"
    RAW_PRICES = "raw_prices"
    GRADED_PRICES = "graded_prices"
    POPULATION_REPORTS = "population_reports"
    PRICE_TRENDS = "price_trends"
    PRICE_HISTORY = "price_history"
    VISION = "vision"

    @property
    def required_plan(self) -> Plan:
        """The lowest plan that includes this feature.

        What ``FeatureUnavailableError`` names, so a caller does not have to
        read a pricing page to understand a refusal.
        """
        return _REQUIRES[self]


class Plan(StrEnum):
    """Four plans, in ascending order. There is no free tier.

    ``StrEnum`` so ``SCRYDEX_PLAN=starter`` and a JSON configuration file
    carry a plain string, and so a plan compares equal to its own name.
    """

    STARTER = "starter"
    GROWTH = "growth"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"

    @property
    def monthly_credits(self) -> int | None:
        """The included allowance, or ``None`` where there is no number.

        ``ENTERPRISE`` is "1,000,000+" and negotiated, so it has no
        allowance the SDK can know. That is what makes ``max_credits``
        mandatory there, rather than a special case written elsewhere.
        """
        return _ALLOWANCES[self]

    @property
    def overage_rate(self) -> float | None:
        """Dollars per credit past the allowance. ``None`` where negotiated."""
        return _OVERAGE[self]

    def has(self, feature: Feature) -> bool:
        return _ORDER.index(self) >= _ORDER.index(feature.required_plan)

    @classmethod
    def from_allowance(cls, allowance: int) -> Plan | None:
        """D-11: the allowance identifies the plan, or identifies nothing.

        ``None`` means the figure matches no row — a plan the SDK does not
        know, which needs ``max_credits`` rather than a guess.
        ``ENTERPRISE`` has no allowance and is never returned.
        """
        for plan, credits in _ALLOWANCES.items():
            if credits == allowance:
                return plan
        return None

    @classmethod
    def parse(cls, value: str | Plan) -> Plan:
        """A configured plan name, case-insensitively, or a ``ConfigError``."""
        if isinstance(value, Plan):
            return value
        try:
            return cls(value.strip().lower())
        except ValueError as exc:
            names = ", ".join(plan.value for plan in cls)
            raise ConfigError(
                f"plan: {value!r} is not a plan; expected one of {names}",
                field="plan",
            ) from exc


# usage.md "Plans", recorded 2026-11-10.
_ALLOWANCES: dict[Plan, int | None] = {
    Plan.STARTER: 5_000,
    Plan.GROWTH: 50_000,
    Plan.PROFESSIONAL: 250_000,
    Plan.ENTERPRISE: None,
}
_OVERAGE: dict[Plan, float | None] = {
    Plan.STARTER: 0.006,
    Plan.GROWTH: 0.002,
    Plan.PROFESSIONAL: 0.0016,
    Plan.ENTERPRISE: None,
}

# usage.md "Feature gating", read as one column per feature: the lowest plan
# whose column says yes. One table, so ``has`` and ``required_plan`` cannot
# disagree.
_REQUIRES: dict[Feature, Plan] = {
    Feature.ALL_TCGS: Plan.STARTER,
    Feature.RAW_PRICES: Plan.STARTER,
    Feature.GRADED_PRICES: Plan.GROWTH,
    Feature.POPULATION_REPORTS: Plan.GROWTH,
    Feature.PRICE_TRENDS: Plan.GROWTH,
    Feature.PRICE_HISTORY: Plan.GROWTH,
    Feature.VISION: Plan.GROWTH,
}

_ORDER = tuple(Plan)
