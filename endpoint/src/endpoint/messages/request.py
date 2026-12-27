"""Holds the request a transport is handed.

A request is fully resolved before it reaches a transport: its URL is
built, its parameters encoded, its body serialised and its credentials
applied. A transport sends it and nothing more.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, replace, fields, field
from types import MappingProxyType

from endpoint.errors import RequestValidationError

from .method import IDEMPOTENT_METHODS
from .headers import merge_headers
from .origins import hide_credentials

if TYPE_CHECKING:
    from collections.abc import (
        AsyncIterable,
        Iterator,
        Sequence,
        Mapping,
    )
    from typing import Any, BinaryIO


__all__ = (
    "headers_without",
    "Request",
)


@dataclass(frozen=True, slots=True)
class Request:
    """One fully resolved HTTP request, ready for a transport.

    Attributes
    ----------
    url : `str`
        The absolute URL, path parameters already substituted and
        encoded. One an API or a caller supplied keeps the query it came
        with.
    params : `tuple[tuple[str, str | bytes], ...]`
        Query parameters to send after any already in `url`. Ordered
        pairs rather than a mapping, so a repeated key survives. A value
        given as `bytes` is kept as it is.
    headers : `Mapping[str, str]`
        Read-only. `with_headers` returns a copy that carries more.
    content : `bytes` | `BinaryIO` | `Iterator` | `AsyncIterable` | `None`
        The serialised body. A file or an iterator of `bytes` is read as it
        is sent, so only once. `None` sends no body at all, which is not
        the same as an empty one.
    files : `tuple[tuple[str, Any], ...]` | `None`
        Multipart parts as ordered pairs, so a repeated name survives.
        `None` for every other body form.
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration, and ``math.inf`` sets no limit.
    idempotency_key : `str` | `None`
        The key the request carries, already among its headers. Its
        presence makes any method safe to repeat.
    is_foreign : `bool`
        Whether it leaves the origin the call was addressed to, so its
        credential headers were removed. An HTTPX transport that made its
        own client also sends none of that client's cookies, ``auth``,
        params or credential headers with it.
    expires : `float` | `None`
        When the call's deadline passes, in seconds on the clock of
        `time.monotonic`. `None` where it has none.

    Raises
    ------
    `RequestValidationError`
        If a header's value is not text.

    Notes
    -----
    Headers, parameters, body and the URL's own query and password are
    left out of the `repr`, since each may hold a credential.
    """

    method:  str
    url:     str
    params:  tuple[tuple[str, str | bytes], ...] = ()
    headers: Mapping[str, str]                   = field(default_factory=dict)
    content: (
        bytes | BinaryIO | Iterator[bytes] | AsyncIterable[bytes] | None
    ) = None
    files:   tuple[tuple[str, Any], ...] | None = None
    timeout: float | None                = None
    idempotency_key: str | None          = None
    is_foreign: bool                     = False
    expires: float | None                = field(default=None, compare=False)

    def __post_init__(self) -> None:
        check_headers(self.headers)
        headers = MappingProxyType(dict(self.headers))
        object.__setattr__(self, "headers", headers)

    @property
    def is_idempotent(self) -> bool:
        """Return whether the method alone makes a repeat safe."""
        return self.method.upper() in IDEMPOTENT_METHODS

    @property
    def is_replayable(self) -> bool:
        """Return whether the body can be sent a second time.

        False where the body or a multipart part is an open file or an
        iterator, which the first attempt leaves read to its end.
        """
        return isinstance(self.content, (bytes, type(None))) and all(
            isinstance(item, (str, bytes, dict, type(None)))
            for _, part in self.files or ()
            for item in (part if isinstance(part, tuple) else (part,))
        )

    def with_headers(self, extra: Mapping[str, str]) -> Request:
        """Return a copy carrying `extra` merged over its headers.

        Names are compared without case, and one in `extra` wins.

        Raises
        ------
        `RequestValidationError`
            If a value in `extra` is not text.
        """
        # Before the merge, which would read `None` as "leave this out".
        check_headers(extra)
        return replace(self, headers=merge_headers(self.headers, extra))

    def with_params(self, extra: Sequence[tuple[str, str | bytes]]) -> Request:
        """Return a copy with `extra` query pairs appended.

        Appended rather than merged: a repeated key is a valid encoding
        for several APIs, so an existing pair is never replaced.
        """
        return replace(self, params=(*self.params, *extra))

    def __str__(self) -> str:
        return f"{self.method} {hide_credentials(self.url)}"

    def __repr__(self) -> str:
        return f"<Request {self}>"

    # A mappingproxy can be neither copied deeply nor pickled.
    def __reduce__(self) -> tuple[Any, ...]:
        values = {spec.name: getattr(self, spec.name) for spec in fields(self)}
        values["headers"] = dict(self.headers)
        return type(self), tuple(values.values())


def headers_without(request: Request, *names: str | None) -> dict[str, str]:
    """Return a request's headers without the ones named, in any case."""
    dropped = {name.lower() for name in names if name is not None}
    return {
        name: value for name, value in request.headers.items()
        if name.lower() not in dropped
    }


def check_headers(headers: Mapping[str, str]) -> None:
    """Raise if a header's value is not text, or its name is empty."""
    for name, value in headers.items():
        if not name:
            raise RequestValidationError("a header has an empty name")
        if not isinstance(value, str):
            raise RequestValidationError(
                f"header {name!r} must be text, got {type(value).__name__}",
            )
