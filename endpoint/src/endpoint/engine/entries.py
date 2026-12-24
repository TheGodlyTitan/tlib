"""Converts responses to and from the bytes a cache stores."""
from __future__ import annotations
from base64 import b64decode, b64encode
import json

from endpoint.messages import Response


__all__ = (
    "ENTRY_FORMAT",
    "write_entry",
    "read_entry",
)


ENTRY_FORMAT = 3
"""Marks what an entry may be trusted for.

An entry of an earlier format may hold the body of a redirect's target, or
one fetched with other credentials than its key names: renewed ones, those of
an auth that picks between several, or those an HTTPX client added. So it
reads as absent.
"""


def write_entry(response: Response) -> bytes:
    """Return one response as the bytes a cache stores.

    ``Set-Cookie`` is left out, so a session never reaches the store.
    """
    headers = {k: v for k, v in response.headers.items() if k != "set-cookie"}
    return json.dumps({
        "format":  ENTRY_FORMAT,
        "headers": headers,
        "content": b64encode(response.content).decode("ascii"),
    }).encode("utf-8")


def read_entry(stored: bytes | None) -> Response | None:
    """Return the response one cache entry holds, or `None`.

    An entry that does not parse reads as absent, so a store shared with
    something else costs a request instead of a failure. So does one of
    another `ENTRY_FORMAT`.
    """
    if stored is None:
        return None
    try:
        entry = json.loads(stored)
        if entry["format"] != ENTRY_FORMAT:
            return None
        response = Response(
            status_code = 200,
            headers     = dict(entry["headers"]),
            content     = b64decode(entry["content"], validate=True),
        )
    except (ValueError, KeyError, TypeError):
        return None
    return response if response.etag else None
