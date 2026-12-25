from __future__ import annotations
from typing import TYPE_CHECKING, Any

from endpoint import (
    HTTPStatusError,
    TransportError,
    ResponseError,
)

from scrydex.errors import (
    ConnectionFailedError,
    AuthenticationError,
    AuthorizationError,
    CreditCapError,
    RateLimitError,
    NotFoundError,
    LibraryError,
    ServerError,
    APIError,
)

from .path import ApiPath

if TYPE_CHECKING:
    from endpoint import EndpointError
    from scrydex.errors import ScrydexException


__all__ = (
    "translate_failure",
    "read_message",
)


def read_message(body: Any) -> str | None:
    """Return the API's explanation, sent as text or inside an object."""
    error        = body["error"]
    message: str = error["message"] if isinstance(error, dict) else str(error)
    return message


# GAP-04: `ERRORS` covers rejected statuses alone, and builds an exception
# only from a message and a response.
def translate_failure(path: str, error: EndpointError) -> ScrydexException:
    """Return the SDK's exception for a failure Endpoint raised."""
    if isinstance(error, HTTPStatusError):
        return status_failure(path, error)
    if isinstance(error, TransportError):
        return ConnectionFailedError(path, str(error))
    if isinstance(error, ResponseError):
        return APIError(f"GET {path} -> {error}")
    # What is left was refused before it was sent.
    return LibraryError(str(error))


def status_failure(path: str, error: HTTPStatusError) -> APIError:
    """Return the SDK's exception for a rejected status."""
    status   = error.status_code
    response = error.response
    message  = error.detail
    if message is None:
        message = response.content.decode("utf-8", "replace")

    # GAP-05: a rule per status could not name every 5xx at once.
    if status >= 500:
        return ServerError(path, status, message)
    match status:
        case 401:
            return AuthenticationError(path, message)
        case 403:
            code = read_code(error.body)
            kind = (
                CreditCapError if code == "CREDIT_CAP_HIT"
                else AuthorizationError
            )
            return kind(path, message, code)
        case 404:
            asked = ApiPath.parse(path)
            return NotFoundError(asked.tcg, asked.resource, asked.id)
        case 429:
            return RateLimitError(path, message, response.retry_after)
    return APIError(f"GET {path} -> {status}: {message}", status)


def read_code(body: Any) -> str:
    """Return the reason code in an error body, or an empty string."""
    error = body.get("error") if isinstance(body, dict) else None
    code  = error.get("code") if isinstance(error, dict) else None
    return str(code or "")
