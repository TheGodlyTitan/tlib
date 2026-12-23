from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial

from .base import EndpointError

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.messages import Response


__all__ = (
    "UnprocessableEntityError",
    "AuthenticationError",
    "InternalServerError",
    "NotModifiedError",
    "BadRequestError",
    "HTTPStatusError",
    "COMBINED_ERRORS",
    "combine_errors",
    "ForbiddenError",
    "RateLimitError",
    "ConflictError",
    "NotFoundError",
    "rebuild_error",
)


class HTTPStatusError(EndpointError):
    """The API returned a status the operation does not accept.

    Attributes
    ----------
    response : `Response`
        The response that carried the status, with its body intact.

    Notes
    -----
    A copied or pickled error keeps its response without `raw`, uploaded
    files and the client's codecs, so its `body` is read as JSON alone.
    """

    # The engine sets this after construction, so a subclass may define an
    # `__init__` of its own.
    _explain: Callable[[], str | None] | None = None

    def __init__(self, message: str, response: Response) -> None:
        super().__init__(message)
        self.response = response

    @property
    def status_code(self) -> int:
        """Return the HTTP status code the API returned."""
        return self.response.status_code

    @property
    def body(self) -> Any:
        """Return the decoded error body, or `None` if it did not decode.

        Read as JSON, then through the client's codecs.
        """
        return self.response.error_body

    @property
    def detail(self) -> str | None:
        """Return the API's own explanation, or `None` if none was found.

        The client's `error_message` says where in the body it is.
        """
        return self._explanation()

    def _explanation(self) -> str | None:
        return None if self._explain is None else self._explain()

    def __str__(self) -> str:
        # Not `detail`, which a subclass may build from this text.
        message     = super().__str__()
        explanation = self._explanation()
        return f"{message}: {explanation}" if explanation else message

    def __reduce__(self) -> tuple[Any, ...]:
        state    = dict(self.__dict__)
        response = self.response
        request  = response.request
        if request is not None and request.files is not None:
            request = replace(request, files=None)
        state["response"] = replace(
            response,
            request = request,
            raw     = None,
            _decode = None,
        )
        # The original reads the client's own function, which may not pickle.
        explanation = self._explanation()
        state["_explain"] = explanation and partial(str, explanation)
        kind  = type(self)
        kinds = vars(kind).get("_PARENTS", (kind,))
        return rebuild_error, (kinds, self.args, state)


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

        `None` where the header is absent or unreadable. The header may
        hold a number or a date.
        """
        return self.response.retry_after


class InternalServerError(HTTPStatusError):
    """HTTP 5xx. The API failed to handle a request it accepted."""


COMBINED_ERRORS: dict[
    tuple[type[HTTPStatusError], type[HTTPStatusError]],
    type[HTTPStatusError],
] = {}
"""Every class `combine_errors` has built, by the two it combines."""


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
            {
                "__module__": base.__module__,
                "__doc__":    error.__doc__,
                "_PARENTS":   (base, error),
            },
        )
        combined = COMBINED_ERRORS.setdefault((base, error), built)
    return combined


def rebuild_error(
    kinds: tuple[type[HTTPStatusError], ...],
    args:  tuple[Any, ...],
    state: dict[str, Any],
) -> HTTPStatusError:
    """Return a copied or unpickled error, its `__init__` not called.

    Parameters
    ----------
    kinds
        The error's class, or the two `combine_errors` joined into it.
    """
    kind = kinds[0] if len(kinds) == 1 else combine_errors(*kinds)
    made = kind.__new__(kind, *args)
    made.__dict__.update(state)
    return made
