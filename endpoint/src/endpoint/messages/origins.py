from __future__ import annotations
from urllib.parse import urlsplit
import re

from endpoint.errors import RequestValidationError


__all__ = (
    "CREDENTIAL_HEADERS",
    "hide_credentials",
    "USER_INFORMATION",
    "DEFAULT_PORTS",
    "same_origin",
    "origin_of",
)


DEFAULT_PORTS: dict[str, int] = {"http": 80, "https": 443}
"""The port each scheme uses when a URL does not name one."""

CREDENTIAL_HEADERS: frozenset[str] = frozenset({
    "authorization",
    "proxy-authorization",
    "cookie",
    "x-api-key",
})
"""Headers stripped when a redirect crosses to another origin.

A redirect to a CDN or storage host must not carry the API credential
with it. `same_origin` decides when that applies.
"""

USER_INFORMATION = re.compile(
    # A password with an unencoded "/", "?" or "#", after a scheme or "//":
    # the text after "user:" is not a port, and a host follows the "@".
    r"^(?:([^/?#@:]*:/+|[^/?#@]*//)"
    r"[^/?#@\[]*:(?!\d*(?:[/?#]|$))[^@]*@(?=[^/?#&=]*(?:[/?#]|$))"
    r"(?:[^/?#]*@)?"
    r"|([^/?#@:]*:/+|[^/?#]*//)?[^/?#]*@)",
)
"""Matches a URL up to the end of its username and password."""


def hide_credentials(url: str) -> str:
    """Return `url` as it may be logged.

    Its query, fragment and password are left out. A signed URL carries a
    credential in its query. The text need not be a valid URL, since the
    error reporting a bad one shows it too.
    """
    found = USER_INFORMATION.match(url)
    if found and ("?" in found[0] or "#" in found[0]):
        # A password holding "?" or "#", or a query or fragment holding "@"
        # after a bad port. Which cannot be told, so only the scheme shows.
        return found[1] or found[2] or ""
    shown = USER_INFORMATION.sub(r"\1\2", url)
    return shown.partition("?")[0].partition("#")[0]


def same_origin(first: str, second: str) -> bool:
    """Return whether two URLs share a scheme, host and port.

    Compared case-insensitively on scheme and host. A URL with no
    explicit port compares equal to one naming that scheme's default.
    """
    return origin_of(first) == origin_of(second)


def origin_of(url: str) -> tuple[str, str, int | None]:
    """Return one URL's origin as a scheme, host and port triple.

    The port is the explicit one, or the scheme's default where the URL
    omits it, so ``https://api.example.com`` and
    ``https://api.example.com:443`` give the same triple. A port that is
    not a number gives `None`, which compares equal only to another
    unparseable port on the same host.

    Raises
    ------
    `RequestValidationError`
        If `url` is not a URL at all, such as one with a broken IPv6 host.
    """
    try:
        split = urlsplit(url)
    except ValueError:
        # Python's own text may quote the address, password included.
        raise RequestValidationError(
            f"{hide_credentials(url)} is not a valid URL",
        ) from None
    scheme = split.scheme.lower()
    host   = (split.hostname or "").lower()

    try:
        explicit = split.port
    except ValueError:
        return (scheme, host, None)

    port = explicit if explicit is not None else DEFAULT_PORTS.get(scheme)
    return (scheme, host, port)
