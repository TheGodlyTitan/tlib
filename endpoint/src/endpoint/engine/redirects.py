"""Decides where a redirect leads and what is sent there."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlsplit
from dataclasses import replace
from ipaddress import IPv4Address, IPv6Address
import re

from endpoint.messages import (
    headers_without,
    is_complete,
    HTTPMethod,
)

from .call import strip_credentials

if TYPE_CHECKING:
    from endpoint.messages import Request, Response


__all__ = (
    "REDIRECT_STATUSES",
    "redirect_request",
    "redirect_url",
    "leave_origin",
    "BODY_HEADERS",
    "reads_again",
    "reads_once",
)


REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
"""Statuses whose ``Location`` names where to go instead."""

BODY_HEADERS: frozenset[str] = frozenset({
    "content-disposition",
    "content-digest",
    "content-encoding",
    "content-language",
    "content-length",
    "content-location",
    "content-md5",
    "content-range",
    "content-type",
    "digest",
    "last-modified",
    "repr-digest",
    "transfer-encoding",
})
"""Headers that describe a body, so a request without one sends none."""

DOTTED = re.compile(r"[0-9]+(?:\.[0-9]+){3}")
"""A host HTTPX reads as an IPv4 address."""


def redirect_request(request: Request, response: Response) -> Request | None:
    """Return the request a redirect asks for, or `None` to stop here.

    GET and HEAD follow every redirect status. Any other method follows
    303 alone, as a GET, because the rest would send a mutation to an
    address its caller never named. That GET has neither the body nor any
    of `BODY_HEADERS`. A GET or HEAD whose body cannot be read again is not
    followed, nor is an address `redirect_url` refuses.
    """
    location = response.headers.get("location")
    if location is None or response.status_code not in REDIRECT_STATUSES:
        return None
    url = redirect_url(request.url, location)
    if url is None:
        return None

    if request.method in (HTTPMethod.GET, HTTPMethod.HEAD):
        if not reads_again(request):
            return None
        return replace(request, url=url, params=())
    if response.status_code != 303:
        return None

    return replace(
        request,
        method  = HTTPMethod.GET,
        url     = url,
        params  = (),
        headers = headers_without(request, *BODY_HEADERS),
        content = None,
        files   = None,
    )


def redirect_url(base: str, location: str) -> str | None:
    """Return the address a ``Location`` names, or `None` to refuse it.

    One that does not parse, whose port is not a number, whose IP address
    cannot exist or whose scheme is not HTTP is refused.

    Parameters
    ----------
    base
        The URL that answered, which a relative address starts from.
    """
    try:
        url  = urljoin(base, location)
        host = urlsplit(url).netloc.rpartition("@")[2]
        port = host.rpartition("]")[2].partition(":")[2]
        if port:
            # As HTTPX reads it, which takes ``+80`` and ``-1`` too.
            int(port)
        # HTTPX refuses these as the next request is built, where the error
        # would blame the caller.
        name = urlsplit(url).hostname or ""
        if host.startswith("["):
            IPv6Address(name)
        elif DOTTED.fullmatch(name):
            IPv4Address(name)
    except ValueError:
        return None
    return url if is_complete(url) else None


def leave_origin(request: Request) -> Request:
    """Return `request` as another origin may see it.

    It has neither credentials nor a ``Host`` header, which names the first
    server and not the one asked next.
    """
    bare = strip_credentials(request)
    return replace(bare, headers=headers_without(bare, "Host"))


def reads_again(request: Request) -> bool:
    """Return whether the whole body of `request` can be sent once more."""
    return isinstance(request.content, (bytes, type(None))) and not any(
        reads_once(item)
        for _, part in request.files or ()
        for item in (part if isinstance(part, tuple) else (part,))
    )


def reads_once(item: object) -> bool:
    """Return whether `item` is a reader that cannot be rewound."""
    if not hasattr(item, "read"):
        return False
    # A file object has `seek` even where it cannot be used.
    seekable = getattr(item, "seekable", None)
    return not (hasattr(item, "seek") if seekable is None else seekable())
