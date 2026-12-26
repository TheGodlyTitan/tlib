from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

from .renewable import RenewableAuth

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from endpoint.messages import Response


__all__ = (
    "ExpiringAuth",
)


@runtime_checkable
class ExpiringAuth(RenewableAuth, Protocol):
    """Credentials that know when to be renewed before the API refuses them.

    Examples
    --------
    .. code-block:: python

        class OAuth:
            token   = ""
            expires = 0.0

            def apply(self, request: Request) -> Request:
                return request.with_headers(
                    {"Authorization": f"Bearer {self.token}"},
                )

            def needs_refresh(self) -> bool:
                return time.monotonic() > self.expires - 30

            def refresh(self, response: Response | None) -> bool:
                self.token, seconds = fetch_token()
                self.expires        = time.monotonic() + seconds
                return True
    """

    def needs_refresh(self) -> bool:
        """Return whether to renew before the next request is signed.

        Asked before every signed request, so it must not do I/O.
        """
        ...

    def refresh(
        self,
        response: Response | None,
    ) -> bool | Awaitable[bool]:
        """Renew the credentials, and return whether they changed.

        Runs under the same rules as `RenewableAuth.refresh`. After `False`
        for a `None` response, the request is sent with what there is.

        Parameters
        ----------
        response
            The 401, its body read. `None` where `needs_refresh` asked.
        """
        ...
