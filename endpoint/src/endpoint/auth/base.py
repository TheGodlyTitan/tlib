from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "Auth",
)


@runtime_checkable
class Auth(Protocol):
    """Applies credentials to a request.

    An SDK may supply any object satisfying this, so a scheme the
    framework does not ship needs no inheritance.
    """

    def apply(self, request: Request) -> Request:
        """Return `request` carrying this scheme's credentials."""
        ...
