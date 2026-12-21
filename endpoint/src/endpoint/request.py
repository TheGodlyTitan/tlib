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
    "OpMethod",
    "Request",
)


class OpMethod(StrEnum):
    """The HTTP method an operation uses.

    Members cover the methods APIs use in practice. A method outside this
    set is passed as a plain string, since nothing in the framework
    assumes a method implies CRUD behaviour.
    """

    GET    = "GET"
    POST   = "POST"
    PUT    = "PUT"
    PATCH  = "PATCH"
    DELETE = "DELETE"
    HEAD   = "HEAD"


IDEMPOTENT_METHODS: frozenset[str] = frozenset({
    OpMethod.GET,
    OpMethod.PUT,
    OpMethod.DELETE,
    OpMethod.HEAD,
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
    """

    method:  str
    url:     str
    params:  tuple[tuple[str, str], ...]   = ()
    headers: Mapping[str, str]             = field(default_factory=dict)
    content: bytes | None                  = None
    files:   Mapping[str, Any] | None      = None
    timeout: float | None                  = None

    @property
    def is_idempotent(self) -> bool:
        """Return whether repeating this request is safe."""
        return self.method in IDEMPOTENT_METHODS

    def with_headers(self, extra: Mapping[str, str]) -> Request:
        """Return a copy carrying `extra` merged over its headers.

        Used by authentication and middleware, which add headers without
        owning the rest of the request.
        """
        merged = {**self.headers, **extra}
        return replace(self, headers=merged)

    def with_params(self, extra: Sequence[tuple[str, str]]) -> Request:
        """Return a copy with `extra` query pairs appended.

        Appended rather than merged: a repeated key is a valid encoding
        for several APIs, so an existing pair is never replaced.
        """
        return replace(self, params=(*self.params, *extra))

    def __str__(self) -> str:
        return f"{self.method} {self.url}"
