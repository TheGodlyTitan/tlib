from __future__ import annotations
from typing import TYPE_CHECKING

from .base import EndpointError

if TYPE_CHECKING:
    from typing import Any
    from endpoint.messages import Response


__all__ = (
    "UnprocessableEntityError",
    "AuthenticationError",
    "InternalServerError",
    "NotModifiedError",
    "BadRequestError",
    "HTTPStatusError",
    "ForbiddenError",
    "RateLimitError",
    "ConflictError",
    "NotFoundError",
)


class HTTPStatusError(EndpointError):
    """The API returned a status the operation does not accept.

    Attributes
    ----------
    response : `Response`
        The response that carried the status, with its body intact.
    """

    def __init__(self, message: str, response: Response) -> None:
        super().__init__(message)
        self.response = response

    @property
    def status_code(self) -> int:
        """Return the HTTP status code the API returned."""
        return self.response.status_code

    @property
    def body(self) -> Any:
        """Return the decoded error body, or `None` if it did not decode."""
        return self.response.json_or_none()


class BadRequestError(HTTPStatusError):
    """HTTP 400. The API rejected the request as malformed."""


class AuthenticationError(HTTPStatusError):
    """HTTP 401. Credentials are missing, expired or invalid."""


class ForbiddenError(HTTPStatusError):
    """HTTP 403. The credentials are valid but lack permission."""


class NotFoundError(HTTPStatusError):
    """HTTP 404. No resource exists at the requested path."""


class NotModifiedError(HTTPStatusError):
    """HTTP 304. The cached copy the request validated is still current."""


class ConflictError(HTTPStatusError):
    """HTTP 409. The request conflicts with the resource's current state."""


class UnprocessableEntityError(HTTPStatusError):
    """HTTP 422. The request parsed but failed the API's validation."""


class RateLimitError(HTTPStatusError):
    """HTTP 429. The client exceeded the API's rate limit."""

    @property
    def retry_after(self) -> float | None:
        """Return the ``Retry-After`` delay in seconds, or `None`.

        `None` where the header is absent or not a number. A date-form
        ``Retry-After`` is not parsed.
        """
        return self.response.retry_after


class InternalServerError(HTTPStatusError):
    """HTTP 5xx. The API failed to handle a request it accepted."""
