from __future__ import annotations
from urllib.parse import quote
import re

from endpoint.errors import RequestValidationError

from .query import query_scalar


__all__ = (
    "encode_segment",
    "same_segment",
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

CLIMBS = re.compile(r"(?:^|[/\\])\.\.?\s*(?:[/\\;?#]|$)")
"""Matches a part that is ``.`` or ``..``, or that a server may read as one.

Some read a backslash as a slash, drop a trailing space, or decode the text
before they cut it at a ``;``, ``?`` or ``#``.
"""


def encode_segment(value: object) -> str:
    """Return `value` percent-encoded as exactly one path segment.

    Reserved characters outside `SEGMENT_SAFE` are encoded, ``/``
    included. The text itself is what `query_scalar` gives, so a value
    reads the same in a path as in a query.

    Raises
    ------
    `RequestValidationError`
        If the value has no text form, or text UTF-8 cannot write, or if
        it is empty, ``.`` or ``..``, or has such a part between slashes. A
        server that decodes the path would read one as another path. The same
        goes for a dot part beside a backslash, or before a ``;``, ``?``,
        ``#`` or trailing space.
    """
    text = query_scalar(value)
    if "" in text.split("/") or CLIMBS.search(text):
        raise RequestValidationError(
            f"{text!r} is not a path value: it is empty, '.' or '..', or has "
            f"such a part between slashes or backslashes, or before a space, "
            f"';', '?' or '#'",
        )
    try:
        return quote(text, safe=SEGMENT_SAFE)
    except UnicodeEncodeError as exc:
        raise RequestValidationError(
            f"a path value cannot be written as UTF-8: {exc.reason}",
        ) from exc


def same_segment(first: object, second: object) -> bool:
    """Return whether two values are written alike in a path.

    An enum member and its value are. Equal values written differently are
    not. Values with no path text are alike if they are equal and of one
    type.
    """
    if first is second:
        return True
    try:
        return encode_segment(first) == encode_segment(second)
    except Exception:  # No text to compare, only the values themselves.
        if type(first) is type(second) and first == second:
            return True
        raise


def check_fixed(name: str, declared: object, supplied: object) -> None:
    """Raise if a call contradicts a value its mount fixed."""
    try:
        same = same_segment(declared, supplied)
    except RequestValidationError as exc:
        # `declared` is left out: the refusal did not print it before.
        raise RequestValidationError(
            f"path parameter {name!r} is fixed by the mount: {exc}",
        ) from exc
    if not same:
        raise RequestValidationError(
            f"path parameter {name!r} is fixed to {declared!r} by the mount "
            f"and cannot be {supplied!r}",
        )
