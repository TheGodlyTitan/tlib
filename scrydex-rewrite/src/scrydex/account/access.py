from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.errors import PlanAccessError, UnknownPlanError
from scrydex.utils import SharedCalls

if TYPE_CHECKING:
    from .namespace import AccountNamespace
    from .plan import Feature, Plan


__all__ = (
    "PlanAccess",
)


class PlanAccess:
    """Knows the account's plan, and refuses what it does not include.

    Parameters
    ----------
    plan : `Plan` | `None`
        The configured plan. `None` reads it from the account when first
        needed.
    """

    def __init__(self, account: AccountNamespace, plan: Plan | None) -> None:
        self._account = account
        self._calls   = SharedCalls()
        self.plan     = plan

    async def read(self) -> Plan:
        """Return the plan, asking the API only until it is known.

        The request is free and proves the credentials, so it comes before
        any billed one.

        Raises
        ------
        `AuthenticationError`
            If the API rejects the key or the team ID.
        `UnknownPlanError`
            If the account's allowance belongs to no known plan.
        """
        return await self._calls.run("plan", self._known, self._ask)

    async def _known(self) -> Plan | None:
        return self.plan

    async def _ask(self) -> Plan:
        usage = await self._account.get_usage()
        if usage.plan is None:
            raise UnknownPlanError(usage.monthly_credits)
        self.plan = usage.plan
        return usage.plan

    async def require(self, *features: Feature) -> None:
        """Raise unless the plan includes every named feature.

        Naming none sends nothing.

        Raises
        ------
        `PlanAccessError`
            If the plan lacks one or more of them.
        """
        if not features:
            return
        plan    = await self.read()
        missing = tuple(
            str(feature) for feature in features if not plan.has(feature)
        )
        if missing:
            raise PlanAccessError(missing, plan=plan)
