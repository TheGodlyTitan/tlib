from __future__ import annotations

from .api_error import APIError


__all__ = (
    "RateLimitError",
)


class RateLimitError(APIError):
    """A request rate limit (HTTP 429).

    Retries stop when the retry budget runs out or ``Retry-After`` exceeds
    the longest wait the client allows.

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    retry_after : `float` | `None`
        Requested delay in seconds, or `None` for a missing or unreadable
        ``Retry-After`` header. A past date gives zero.
    """

    status_code = 429

    def __init__(
        self,
        path:        str,
        message:     str,
        retry_after: float | None = None,
    ) -> None:
        self.path        = path
        self.message     = message
        self.retry_after = retry_after

        super().__init__(f"GET {path} -> 429: {message}")
