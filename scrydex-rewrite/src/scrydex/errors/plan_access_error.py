from __future__ import annotations
from typing import TYPE_CHECKING

from .library_error import LibraryError

if TYPE_CHECKING:
    from scrydex.account import Plan


__all__ = (
    "PlanAccessError",
)


class PlanAccessError(LibraryError):
    """A request for features unavailable on the account's plan.

    An empty result for an available feature is valid.

    Attributes
    ----------
    features : `tuple[str, ...]`
        Names of the requested features the plan excludes.
    plan : `Plan`
        Account plan used for the check.
    """

    def __init__(self, features: tuple[str, ...], plan: Plan) -> None:
        self.features = features
        self.plan     = plan

        named = " and ".join(str(feature) for feature in features)
        super().__init__(f"the {plan} plan does not include {named}")
