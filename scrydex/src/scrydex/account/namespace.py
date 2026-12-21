"""The account surface, and the one endpoint behind it.

The namespace uses `USAGE_PATH` from `scrydex.api` so it requests the
same endpoint the transport exempts from the credit cap.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.errors import LocalOnlyError
from scrydex.api import USAGE_PATH

from .usage import AccountUsage

if TYPE_CHECKING:
    from scrydex.core import BaseClient

    from .plan import Plan


__all__ = (
    "AccountNamespace",
)


class AccountNamespace:
    """The account behind the API key, reached as ``client.account``.

    Parameters
    ----------
    client : `BaseClient`
        The runtime whose session the account is read over. A client
        with no session has no account to read, and every call here
        refuses.
    """

    def __init__(self, client: BaseClient) -> None:
        self._client = client

    async def get_usage(self) -> AccountUsage:
        """Fetch the account's current billing period usage from the API.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session.

        Notes
        -----
        Each call fetches a fresh reading.
        ``docs/usage.md`` records what the request costs.
        """
        if self._client._http is None:  # naming: ignore[VIS013] -- host contract
            raise LocalOnlyError(USAGE_PATH)

        response = await self._client._http.get(  # naming: ignore[VIS013]
            USAGE_PATH,
        )
        return AccountUsage.model_validate(response.data)

    async def resolve_plan(self) -> Plan | None:
        """Return the plan identified by the account's monthly allowance.

        Returns
        -------
        `Plan` | `None`
            The plan, or `None` if the SDK does not recognise the allowance.

        Raises
        ------
        `LocalOnlyError`
            If the client has no API session.
        """
        return (await self.get_usage()).plan
