"""Holds the request a transport is handed, and the method it carries.

A request is fully resolved before it reaches a transport: its URL is
built, its parameters encoded, its body serialised and its credentials
applied. A transport sends it and nothing more.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field, replace
from enum import StrEnum

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import Any


__all__ = (
    "IDEMPOTENT_METHODS",
    "RequestOptions",
    "merge_headers",
    "OpMethod",
    "Request",
)


class OpMethod(StrEnum):
    """The HTTP method an operation uses.

    Members cover the methods APIs use in practice. A method outside this
    set is passed as a plain string, since nothing in the framework
    assumes a method implies CRUD behaviour.
    """

    GET     = "GET"
    POST    = "POST"
    PUT     = "PUT"
    PATCH   = "PATCH"
    DELETE  = "DELETE"
    HEAD    = "HEAD"
    OPTIONS = "OPTIONS"


IDEMPOTENT_METHODS: frozenset[str] = frozenset({
    OpMethod.GET,
    OpMethod.PUT,
    OpMethod.DELETE,
    OpMethod.HEAD,
    OpMethod.OPTIONS,
})
"""Methods a retry may repeat without risking a duplicate side effect.

``POST`` and ``PATCH`` are absent: repeating one can create a second
resource or apply a change twice.
"""


@dataclass(frozen=True, slots=True)
class Request:
    """One fully resolved HTTP request, ready for a transport.

    Attributes
    ----------
    url : `str`
        The absolute URL, path parameters already substituted and
        encoded. Query parameters are not in it; they are in `params`.
    params : `tuple[tuple[str, str], ...]`
        Query parameters as ordered pairs rather than a mapping, so a
        repeated key survives.
    content : `bytes` | `None`
        The serialised body. `None` sends no body at all, which is not
        the same as an empty one.
    files : `Mapping[str, Any]` | `None`
        Multipart parts, where the operation declared a multipart body.
        `None` for every other body form.
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration.
    idempotency_key : `str` | `None`
        The key the request carries, already among its headers. Its
        presence makes any method safe to repeat.

    Notes
    -----
    Headers, parameters and body are left out of the `repr`, since each
    may hold a credential.
    """

    method:  str
    url:     str
    params:  tuple[tuple[str, str], ...] = field(default=(), repr=False)
    headers: Mapping[str, str]           = field(
        default_factory = dict,
        repr            = False,
    )
    content: bytes | None                = field(default=None, repr=False)
    files:   Mapping[str, Any] | None    = field(default=None, repr=False)
    timeout: float | None                = None
    idempotency_key: str | None          = field(default=None, repr=False)

    @property
    def is_idempotent(self) -> bool:
        """Return whether repeating this request is safe."""
        return self.method.upper() in IDEMPOTENT_METHODS

    @property
    def is_replayable(self) -> bool:
        """Return whether the body can be sent a second time.

        False where a multipart part is an open file, which the first
        attempt leaves read to its end.
        """
        parts = (self.files or {}).values()
        return all(
            isinstance(item, (str, bytes, dict, type(None)))
            for part in parts
            for item in (part if isinstance(part, tuple) else (part,))
        )

    def with_headers(self, extra: Mapping[str, str]) -> Request:
        """Return a copy carrying `extra` merged over its headers.

        Used by authentication and middleware, which add headers without
        owning the rest of the request.
        """
        return replace(self, headers=merge_headers(self.headers, extra))

    def with_params(self, extra: Sequence[tuple[str, str]]) -> Request:
        """Return a copy with `extra` query pairs appended.

        Appended rather than merged: a repeated key is a valid encoding
        for several APIs, so an existing pair is never replaced.
        """
        return replace(self, params=(*self.params, *extra))

    def __str__(self) -> str:
        # A followed or signed URL may carry a credential in its query.
        address = self.url.partition("?")[0]
        return f"{self.method} {address}"


@dataclass(frozen=True, slots=True)
class RequestOptions:
    """Per-call settings an operation accepts by declaring a parameter.

    An operation opts in with ``options: RequestOptions | None = None``.
    The parameter is recognised by its annotation, whatever its name.

    Attributes
    ----------
    timeout : `float` | `None`
        Seconds for one attempt. `None` uses the client's.
    deadline : `float` | `None`
        Seconds for the whole call, retries and waits included. `None`
        uses the client's.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str]`
        Extra headers, winning over every declared one.
    """

    timeout:         float | None      = None
    deadline:        float | None      = None
    idempotency_key: str | None        = field(default=None, repr=False)
    headers:         Mapping[str, str] = field(
        default_factory = dict,
        repr            = False,
    )


def merge_headers(
    base:  Mapping[str, str],
    extra: Mapping[str, str],
) -> dict[str, str]:
    """Return `extra` merged over `base`, names compared without case."""
    replaced = {name.lower() for name in extra}
    kept     = {k: v for k, v in base.items() if k.lower() not in replaced}
    return {**kept, **extra}
