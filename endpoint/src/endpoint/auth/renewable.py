from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

from .base import Auth

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from endpoint.messages import Response


__all__ = (
    "RenewableAuth",
)


@runtime_checkable
class RenewableAuth(Auth, Protocol):
    """Credentials that can be renewed when the API refuses them.

    Examples
    --------
    .. code-block:: python

        class OAuth:
            token = ""

            def apply(self, request: Request) -> Request:
                return request.with_headers(
                    {"Authorization": f"Bearer {self.token}"},
                )

            def refresh(self, response: Response) -> bool:
                self.token = fetch_token()
                return True
    """

    def refresh(self, response: Response) -> bool | Awaitable[bool]:
        """Renew the credentials, and return whether to send again.

        Called when a signed request is answered with a 401, and may do
        I/O. An `AsyncClient` awaits it where it is a coroutine function.
        One client runs it once at a time, and calls refused meanwhile use
        what it renewed. What it raises reaches the caller, with two
        exceptions. A `TransportError` counts as a failed attempt, which a
        retry policy may repeat. An `EndpointTimeoutError` becomes the cause
        of a `DeadlineExceededError` where the call's deadline leaves no more
        time than its timeout allows, or it has no timeout.

        Parameters
        ----------
        response
            The 401, its body read.
        """
        ...
