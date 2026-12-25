from __future__ import annotations
from urllib.parse import urlsplit
import re

from endpoint.errors import ConfigurationError, RequestValidationError


__all__ = (
    "CREDENTIAL_HEADERS",
    "check_late_password",
    "hide_credentials",
    "USER_INFORMATION",
    "LATE_PASSWORD",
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
    # The "@" is looked for once at the start, not again after each ":".
    r"^(?:([^/?#@:]*:/+|[^/?#@]*//)(?=[^/?#@\[]*:)"
    r"(?=[^@]*@[^/?#&=]*(?:[/?#]|$))"
    r"[^/?#@\[]*:(?!\d*(?:[/?#]|$))[^@]*@(?=[^/?#&=]*(?:[/?#]|$))"
    r"(?:[^/?#]*@)?"
    r"|([^/?#@:]*:/+|[^/?#]*//)?[^/?#]*@)",
)
"""Matches a URL up to the end of its username and password."""

LATE_PASSWORD = re.compile(
    # The address is empty, or has a port, a user name or an IPv6 host.
    r"^((?:[^/?#@:]*:)?//)(?=/|[^/?#]*[:@])[^/?#]*/[^?#]*@",
)
"""Matches a URL whose path holds an ``@`` that may end a password."""


def hide_credentials(url: str) -> str:
    """Return `url` as it may be logged.

    Its query, fragment and password are left out. A signed URL carries a
    credential in its query. The text need not be a valid URL, since the
    error reporting a bad one shows it too. Only the scheme is shown of one
    such as ``http://a.test:80/@me``, which has the form of a password with
    an unencoded ``/``.
    """
    unsure = LATE_PASSWORD.match(url)
    if unsure:
        return f"{unsure[1]}..."
    found = USER_INFORMATION.match(url)
    if found and ("?" in found[0] or "#" in found[0]):
        # A password holding "?" or "#", or a query or fragment holding "@"
        # after a bad port. Which cannot be told, so only the scheme shows.
        return found[1] or found[2] or ""
    shown = USER_INFORMATION.sub(r"\1\2", url)
    return shown.partition("?")[0].partition("#")[0]


def check_late_password(setting: str, host: str) -> None:
    """Raise if a host may hold a password with an unencoded ``/``.

    What comes before the slash then reads as a host and port, and an ``@``
    follows. ``http://a.test:8080/@me`` has the same form.

    Parameters
    ----------
    setting
        What the error calls `host`, whose text it leaves out.

    Raises
    ------
    `ConfigurationError`
        If the address is empty or has a ``:`` or an ``@``, and an ``@``
        comes after it.
    """
    address       = re.sub("^[^/?#@:]*://", "", host)
    name, *beyond = re.split("[/?#]", address, maxsplit=1)
    if (not name or ":" in name or "@" in name) and "@" in "".join(beyond):
        raise ConfigurationError(
            f"{setting} is not a URL such as https://api.example.com: it has "
            f"an '@' after a '/', '?' or '#'; percent-encode the user name "
            f"and password, or write %40 in the path",
        )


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
