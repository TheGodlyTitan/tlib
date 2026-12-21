from __future__ import annotations
from urllib.parse import quote

from endpoint.errors import RequestValidationError

from .query import query_scalar


__all__ = (
    "encode_segment",
    "SEGMENT_SAFE",
    "check_fixed",
)


SEGMENT_SAFE = ":@!$&'()*+,;="
"""Characters left literal inside a path segment.

RFC 3986 allows each of these in a ``pchar``, so encoding them would
corrupt an identifier that legitimately contains one. A namespaced id
such as ``minecraft:apple`` is the common case, and percent-encoding its
colon produces a path the API does not recognise.

``/``, ``?``, ``#``, ``%`` and space are absent, so each is encoded.
``/`` is the one that matters: an id containing a slash must stay one
segment rather than widening the path it is substituted into.
"""


def encode_segment(value: object) -> str:
    """Return `value` percent-encoded as exactly one path segment.

    Reserved characters outside `SEGMENT_SAFE` are encoded, ``/``
    included. The text itself is what `query_scalar` gives, so a value
    reads the same in a path as in a query.
    """
    return quote(query_scalar(value), safe=SEGMENT_SAFE)


def check_fixed(name: str, declared: object, supplied: object) -> None:
    """Raise if a call contradicts a value its mount fixed.

    Compared as path text, so an enum member and its value agree.
    """
    if encode_segment(declared) != encode_segment(supplied):
        raise RequestValidationError(
            f"path parameter {name!r} is fixed to {declared!r} by the mount "
            f"and cannot be {supplied!r}",
        )
