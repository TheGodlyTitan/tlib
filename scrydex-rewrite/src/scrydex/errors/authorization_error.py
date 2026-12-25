from __future__ import annotations

from .api_error import APIError


__all__ = (
    "AuthorizationError",
)


class AuthorizationError(APIError):
    """A refusal to authorize the request (HTTP 403).

    Attributes
    ----------
    path : `str`
        Requested API path.
    message : `str`
        API error message or fallback response text.
    code : `str`
        Reason code, empty when absent from the response.
    """

    status_code = 403

    def __init__(self, path: str, message: str, code: str = "") -> None:
        self.path    = path
        self.message = message
        self.code    = code

        detail = f"{code}: {message}" if code else message
        super().__init__(f"GET {path} -> 403: {detail}")
