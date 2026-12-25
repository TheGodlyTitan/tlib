from __future__ import annotations

from .api_error import APIError


__all__ = (
    "ConnectionFailedError",
)


class ConnectionFailedError(APIError):
    """A request that got no usable response.

    Attributes
    ----------
    path : `str`
        Requested API path.
    reason : `str`
        Why no response could be used.
    """

    def __init__(self, path: str, reason: str) -> None:
        self.path   = path
        self.reason = reason

        super().__init__(f"GET {path} got no response: {reason}")
