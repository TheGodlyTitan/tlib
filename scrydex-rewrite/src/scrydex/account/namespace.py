from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.utils import validate_model

from .usage import AccountUsage

if TYPE_CHECKING:
    from scrydex.api import ApiClient
    from .plan import Plan


__all__ = (
    "AccountNamespace",
)


class AccountNamespace:
    """The account behind the API key, reached as ``client.account``."""

    def __init__(self, api: ApiClient) -> None:
        self._api = api

    async def get_usage(self) -> AccountUsage:
        """Return the current billing period's usage, read afresh.

        Costs no credit, and works after the credit cap is reached.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session.
        """
        response = await self._api.send(self._api.account.usage_request())
        return validate_model(AccountUsage, response.data)

    async def resolve_plan(self) -> Plan | None:
        """Return the plan the account's monthly allowance belongs to.

        Returns
        -------
        `Plan` | `None`
            The plan, or `None` if the SDK does not know the allowance.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session.
        """
        return (await self.get_usage()).plan
