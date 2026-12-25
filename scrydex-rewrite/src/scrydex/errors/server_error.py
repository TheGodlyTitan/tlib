from __future__ import annotations

from .api_error import APIError


__all__ = (
    "ServerError",
)


class ServerError(APIError):
    """A server failure (HTTP 5xx) reported without a retry.

    Attributes
    ----------
    path : `str`
        Requested API path.
    status_code : `int`
        HTTP status returned by the server.
    message : `str`
        API error message or fallback response text.
    """

    def __init__(self, path: str, status_code: int, message: str) -> None:
        self.path        = path
        self.status_code = status_code
        self.message     = message

        super().__init__(f"GET {path} -> {status_code}: {message}")
