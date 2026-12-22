from __future__ import annotations
from typing import TYPE_CHECKING

from .status import (
    UnprocessableEntityError,
    AuthenticationError,
    InternalServerError,
    NotModifiedError,
    BadRequestError,
    HTTPStatusError,
    ForbiddenError,
    RateLimitError,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from endpoint.messages import Response


__all__ = (
    "combine_errors",
    "response_error",
    "STATUS_ERRORS",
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


COMBINED_ERRORS: dict[
    tuple[type[HTTPStatusError], type[HTTPStatusError]],
    type[HTTPStatusError],
] = {}
"""Every class `combine_errors` has built, by the two it combines."""


def response_error(
    response: Response,
    rules:    Mapping[int, ErrorRule],
    base:     type[HTTPStatusError] | None = None,
) -> HTTPStatusError:
    """Return the exception one rejected response becomes.

    A rule that is a function reads the response, for an API answering
    two different failures with one status. It returns `None` to leave
    the choice to the framework's own mapping.

    Parameters
    ----------
    base
        The client's `ERROR_BASE`. The exception also belongs to it.
    """
    error = error_class(response, rules, base)
    return error(
        f"{response.request} returned {response.status_code}", response,
    )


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


def combine_errors(
    base:  type[HTTPStatusError],
    error: type[HTTPStatusError],
) -> type[HTTPStatusError]:
    """Return a class that is both, built once for each pair.

    What `base` defines wins over `error`. Where one already extends the
    other, that one is returned.
    """
    if issubclass(error, base):
        return error
    if issubclass(base, error):
        return base
    combined = COMBINED_ERRORS.get((base, error))
    if combined is None:
        built = type(
            f"{base.__name__}[{error.__name__}]",
            (base, error),
            {"__module__": base.__module__, "__doc__": error.__doc__},
        )
        combined = COMBINED_ERRORS.setdefault((base, error), built)
    return combined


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
