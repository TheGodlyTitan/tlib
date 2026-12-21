"""Transport helpers that hold no session and send no requests.

Notes
-----
``src/scrydex/api/http.py`` owns the HTTP session.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlencode
import email.utils
import datetime
import asyncio
import random

import httpx

from scrydex.utils import utcnow

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "USAGE_PATH",
    "error_detail",
    "path_parts",
    "request_key",
)


USAGE_PATH = "/account/v1/usage"
"""The account usage path, exempt from the credit cap."""

BACKOFF_BASE = 0.5
"""The delay before the first retry, in seconds."""

BACKOFF_CEILING = 8.0
"""The maximum backoff or accepted retry delay, in seconds."""

RETRY_STATUSES = frozenset({429})
"""HTTP statuses eligible for retries.

Notes
-----
``docs/http.md`` lists retries for both statuses and transport errors.
"""

sleep = asyncio.sleep
"""The coroutine the retry loop waits with."""


def error_detail(response: httpx.Response) -> tuple[str, str]:
    """Return the message and reason code for a failed response.

    Returns
    -------
    `tuple[str, str]`
        The message and reason code from an ``error`` object, or the
        string-form error and an empty code. When the error field cannot
        be read, return the raw response text and an empty code.
    """
    try:
        error = response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return response.text, ""
    if isinstance(error, dict):
        return error.get("message", ""), error.get("code", "")
    return str(error), ""


def path_parts(path: str) -> tuple[str, str, str]:
    """Return the game, resource and ID a request path names.

    Every API path is
    ``/{tcg}/{version}/{resource}[/{id}[/{resource}]]``, so the
    segments past the version alternate resource, ID, resource.

    Parameters
    ----------
    path : `str`
        The API path to read.

    Returns
    -------
    `tuple[str, str, str]`
        The game, the last resource segment and the last ID segment.
        A collection path ends on a resource and gives an empty ID; a
        nested path such as ``expansions/{id}/cards`` gives its parent's
        ID.
    """
    parts = path.strip("/").split("/")
    tail  = parts[2:]
    resources, ids = tail[0::2], tail[1::2]
    return (
        parts[0] if parts else "",
        resources[-1] if resources else "",
        ids[-1] if ids else "",
    )


def canonical_params(params: dict[str, Any] | None = None) -> str:
    """Return URL-encoded query parameters in key order.

    Parameters
    ----------
    params : `dict[str, Any]` | `None`
        The parameters to encode. `None` and empty both give an empty
        string.
    """
    return urlencode(sorted((params or {}).items()))


def request_key(path: str, params: dict[str, Any] | None = None) -> str:
    """Return the key a response is stored under, from the request alone.

    Parameters
    ----------
    params : `dict[str, Any]` | `None`
        The query parameters. `None` keys the path alone.

    Returns
    -------
    `str`
        The path, and the canonical query after a ``?`` if there is one.
    """
    query = canonical_params(params)
    return f"{path}?{query}" if query else path


def backoff(attempt: int) -> float:
    """Return the delay before a retry, in seconds.

    Draw uniformly between zero and `BACKOFF_BASE` doubled per attempt,
    with the upper bound capped at `BACKOFF_CEILING`.

    Parameters
    ----------
    attempt : `int`
        The index of the failed attempt, starting at zero.
    """
    return random.uniform(0.0, min(BACKOFF_BASE * 2**attempt, BACKOFF_CEILING))


def retry_after(raw: str | None) -> float | None:
    """Return the wait a ``Retry-After`` header asks for, in seconds.

    Both legal forms are read, a count of seconds and an HTTP-date.

    Returns
    -------
    `float` | `None`
        The wait in seconds, never negative. `None` for a missing or
        unparseable header.
    """
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        utc  = datetime.timezone.utc
        when = when.replace(tzinfo=utc)
    return max(0.0, (when - utcnow()).total_seconds())