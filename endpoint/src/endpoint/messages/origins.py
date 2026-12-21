from __future__ import annotations
from urllib.parse import urlsplit


__all__ = (
    "CREDENTIAL_HEADERS",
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
    """
    split  = urlsplit(url)
    scheme = split.scheme.lower()
    host   = (split.hostname or "").lower()

    try:
        explicit = split.port
    except ValueError:
        return (scheme, host, None)

    port = explicit if explicit is not None else DEFAULT_PORTS.get(scheme)
    return (scheme, host, port)
