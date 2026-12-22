"""Tells GitHub's two meanings of a 403 apart."""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import HTTPStatusError, RateLimitError, integer_header

if TYPE_CHECKING:
    from endpoint import Response


__all__ = (
    "classify_forbidden",
)


def classify_forbidden(response: Response) -> type[HTTPStatusError] | None:
    """Return `RateLimitError` for a spent allowance, else `None`.

    GitHub answers a spent allowance with 403 or 429. ``Retry-After``
    marks the secondary limit, which leaves the counter above zero.
    """
    spent = integer_header(response, "x-ratelimit-remaining") == 0
    if spent or "retry-after" in response.headers:
        return RateLimitError
    return None
