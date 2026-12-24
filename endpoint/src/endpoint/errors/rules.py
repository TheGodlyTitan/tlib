from __future__ import annotations
from typing import TYPE_CHECKING

from .configuration import ConfigurationError
from .status import (
    UnprocessableEntityError,
    AuthenticationError,
    InternalServerError,
    NotModifiedError,
    BadRequestError,
    HTTPStatusError,
    ForbiddenError,
    RateLimitError,
    combine_errors,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from endpoint.messages import Response


__all__ = (
    "response_error",
    "STATUS_ERRORS",
    "check_errors",
    "status_error",
    "error_class",
    "ErrorRule",
)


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


def check_errors(rules: Mapping[Any, Any]) -> None:
    """Raise if an error map could never match, or names no exception.

    Raises
    ------
    `ConfigurationError`
        If a key is not an integer, or a value cannot be called.
    """
    for status, rule in rules.items():
        if not isinstance(status, int):
            raise ConfigurationError(
                f"ERRORS names the status {status!r}; write it as an integer",
            )
        if not callable(rule):
            raise ConfigurationError(
                f"ERRORS maps {status} to {rule!r}, which is neither an "
                f"exception class nor a function",
            )


def response_error(
    response: Response,
    rules:    Mapping[int, ErrorRule],
    base:     type[HTTPStatusError] | None = None,
    expected: int | None                   = None,
) -> HTTPStatusError:
    """Return the exception one rejected response becomes.

    A rule that is a function reads the response, for an API answering
    two different failures with one status. It returns `None` to leave
    the choice to the framework's own mapping.

    Parameters
    ----------
    base
        The client's `ERROR_BASE`. The exception also belongs to it.
    expected
        The one status the operation accepts. Named in the message where
        the API answered with another 2xx.
    """
    error   = error_class(response, rules, base)
    message = f"{response.request} returned {response.status_code}"
    if expected is not None and response.is_success:
        message = f"{message}, expected {expected}"
    return error(message, response)


def error_class(
    response: Response,
    rules:    Mapping[int, ErrorRule],
    base:     type[HTTPStatusError] | None = None,
) -> type[HTTPStatusError]:
    """Return the class of the exception one rejected response becomes."""
    status = response.status_code
    rule   = rules.get(status)
    chosen = rule if rule is None or isinstance(rule, type) else rule(response)
    error: type[HTTPStatusError] = chosen or status_error(status)
    return error if base is None else combine_errors(base, error)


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
