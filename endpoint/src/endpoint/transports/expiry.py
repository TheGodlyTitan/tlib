from __future__ import annotations
from typing import TYPE_CHECKING
import time

from endpoint.errors import EndpointTimeoutError

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "check_expiry",
)


def check_expiry(request: Request) -> None:
    """Raise if the deadline of the call `request` belongs to has passed.

    Raises
    ------
    `EndpointTimeoutError`
        If it has.
    """
    if request.expires is not None and time.monotonic() >= request.expires:
        raise EndpointTimeoutError(f"{request} ran past its deadline")
