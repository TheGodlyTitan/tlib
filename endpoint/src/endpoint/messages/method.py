from __future__ import annotations
from enum import StrEnum


__all__ = (
    "IDEMPOTENT_METHODS",
    "HTTPMethod",
)


class HTTPMethod(StrEnum):
    """The HTTP method of a request.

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
    HTTPMethod.GET,
    HTTPMethod.PUT,
    HTTPMethod.DELETE,
    HTTPMethod.HEAD,
    HTTPMethod.OPTIONS,
    "QUERY",  # RFC 10008
})
"""Methods a retry may repeat without risking a duplicate side effect.

``POST`` and ``PATCH`` are absent: repeating one can create a second
resource or apply a change twice.
"""
