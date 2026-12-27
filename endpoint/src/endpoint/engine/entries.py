"""Converts responses to and from the bytes a cache stores."""
from __future__ import annotations
from base64 import b64decode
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

    One line of JSON, then the body as it is. ``Set-Cookie`` is left out, so
    a session never reaches the store.
    """
    headers = {k: v for k, v in response.headers.items() if k != "set-cookie"}
    head    = json.dumps({
        "format":  ENTRY_FORMAT,
        "headers": headers,
        "size":    len(response.content),
    })
    return b"%b\n%b" % (head.encode("utf-8"), response.content)


def read_entry(stored: bytes | None) -> Response | None:
    """Return the response one cache entry holds, or `None`.

    An entry that does not parse reads as absent, so a store shared with
    something else costs a request instead of a failure. So does one of
    another `ENTRY_FORMAT`, or whose body is not of the size it names. One
    written when the body was Base64 within the JSON is still read.
    """
    if stored is None:
        return None
    try:
        # JSON is written without a line break, so the first ends it.
        head, framed, content = stored.partition(b"\n")
        entry = json.loads(head)
        if entry["format"] != ENTRY_FORMAT:
            return None
        if not framed:
            content = b64decode(entry["content"], validate=True)
        elif len(content) != entry["size"]:
            return None
        response = Response(
            status_code = 200,
            headers     = dict(entry["headers"]),
            content     = bytes(content),
        )
    except (ValueError, KeyError, TypeError):
        return None
    return response if response.etag else None
