from __future__ import annotations

from .api_error import APIError


__all__ = (
    "AuthenticationError",
)


class AuthenticationError(APIError):
    """An authentication failure (HTTP 401).

    The response does not distinguish a bad API key from a bad team ID.

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    """

    status_code = 401

    def __init__(self, path: str, message: str) -> None:
        self.path    = path
        self.message = message

        super().__init__(f"GET {path} -> 401: {message}")
