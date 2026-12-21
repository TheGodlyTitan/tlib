"""Holds every exception the framework raises.

Nothing in this module imports from the rest of the package, so any layer
may raise from it. An SDK extends these rather than defining a parallel
hierarchy: `ScrydexNotFound(NotFoundError)` keeps `except NotFoundError`
working for callers who never heard of Scrydex.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any

    from .response import Response


__all__ = (
    "UnprocessableEntityError",
    "ResponseValidationError",
    "RequestValidationError",
    "ResponseDecodingError",
    "RequestEncodingError",
    "EndpointTimeoutError",
    "DeadlineExceededError",
    "AuthenticationError",
    "InternalServerError",
    "ConfigurationError",
    "HTTPStatusError",
    "NotModifiedError",
    "DefinitionError",
    "PaginationError",
    "BadRequestError",
    "RateLimitError",
    "TransportError",
    "ForbiddenError",
    "ResponseError",
    "EndpointError",
    "ConflictError",
    "NotFoundError",
    "RequestError",
    "response_error",
    "status_error",
    "STATUS_ERRORS",
    "ErrorRule",
)


class EndpointError(Exception):
    """Base class for every error this framework raises."""


# ── Declaration And Configuration ────────────────────────────────────────────

class DefinitionError(EndpointError):
    """An API declaration is malformed.

    Raised while a `Client`, `Namespace` or `Resource` subclass is being
    defined, or on the first call that reaches a broken declaration. A
    path template naming a parameter no operation supplies, a `@resource`
    mounted on a `Client`, or two operations claiming the same name all
    land here.
    """


class ConfigurationError(EndpointError):
    """A client is configured in a way that cannot serve a request.

    Raised for a missing host, a transport mismatched to the execution
    mode, or use of a client that has already been closed.
    """


# ── Request Construction ─────────────────────────────────────────────────────

class RequestError(EndpointError):
    """A request could not be built or sent."""


class RequestValidationError(RequestError):
    """Supplied arguments do not satisfy an operation's declaration.

    Raised before any network call, so a request that fails this way
    never leaves the process and never costs quota.
    """


class RequestEncodingError(RequestError):
    """A request body could not be encoded."""


# ── Transport ────────────────────────────────────────────────────────────────

class TransportError(EndpointError):
    """The network call failed before a response arrived.

    Wraps the underlying transport's own error, which stays available as
    `__cause__`.
    """


class EndpointTimeoutError(TransportError):
    """A single network call exceeded its timeout."""


class DeadlineExceededError(EndpointError):
    """A whole operation exceeded its deadline, retries included.

    Distinct from `EndpointTimeoutError`, which covers one attempt.
    """


# ── HTTP Status ──────────────────────────────────────────────────────────────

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


# ── Response Processing ──────────────────────────────────────────────────────

class ResponseError(EndpointError):
    """A response arrived but could not be turned into a result."""


class ResponseDecodingError(ResponseError):
    """A response body was not valid for its declared media type."""


class ResponseValidationError(ResponseError):
    """A decoded body did not satisfy the operation's response model.

    Wraps whatever the model adapter raised, which stays available as
    `__cause__`.
    """


class PaginationError(EndpointError):
    """A paginated traversal could not continue.

    Raised when a page is missing the cursor or link its strategy needs,
    or when a traversal revisits a cursor it has already seen.
    """


# ── Status Mapping ───────────────────────────────────────────────────────────

STATUS_ERRORS: dict[int, type[HTTPStatusError]] = {
    304: NotModifiedError,
    400: BadRequestError,
    401: AuthenticationError,
    403: ForbiddenError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
    429: RateLimitError,
}
"""Default exception per HTTP status, before any declared override."""


type ErrorRule = (
    type[HTTPStatusError]
    | Callable[[Response], type[HTTPStatusError] | None]
)
"""One status's exception, or a function choosing it from the response."""


def response_error(
    response: Response,
    rules:    Mapping[int, ErrorRule],
) -> HTTPStatusError:
    """Return the exception one rejected response becomes.

    A rule that is a function reads the response, for an API answering
    two different failures with one status. It returns `None` to leave
    the choice to the framework's own mapping.
    """
    status = response.status_code
    rule   = rules.get(status)
    chosen = rule if rule is None or isinstance(rule, type) else rule(response)
    error: type[HTTPStatusError] = chosen or status_error(status)
    return error(f"{response.request} returned {status}", response)


def status_error(
    status:    int,
    overrides: Mapping[int, type[HTTPStatusError]] | None = None,
) -> type[HTTPStatusError]:
    """Return the exception class for one HTTP status code.

    Resolution runs most specific first: an exact match in `overrides`,
    then an exact match in `STATUS_ERRORS`, then the class for the status
    family. Any unmapped 5xx is `InternalServerError`; anything else
    unmapped is `HTTPStatusError`.

    Parameters
    ----------
    overrides : `Mapping[int, type[HTTPStatusError]]` | `None`
        Per-operation or per-component mappings that win over the
        defaults. `None` consults the defaults alone.
    """
    if overrides is not None:
        mapped = overrides.get(status)
        if mapped is not None:
            return mapped

    default = STATUS_ERRORS.get(status)
    if default is not None:
        return default

    if 500 <= status < 600:
        return InternalServerError

    return HTTPStatusError
