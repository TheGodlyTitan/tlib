from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
import re

from endpoint.errors import (
    RequestValidationError,
    ConfigurationError,
    DefinitionError,
)

from .origins import (
    USER_INFORMATION,
    check_late_password,
    hide_credentials,
)
from .template import PathTemplate, check_query

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "fill_address",
    "is_complete",
    "is_sendable",
    "check_host",
)


PORT = re.compile(r"https?://[^/]*:([^/:@\]]*)(?:/|$)", re.IGNORECASE)
"""Matches a complete URL up to the end of the port it is written with."""


HOST_END = re.compile(
    r"https?://(?:[^/]*@)?[^/@]*?[^/@}]((?:\{[^{}/]*\})+)(?::[^/:@\]]*)?(?:/|$)",
    re.IGNORECASE,
)
"""Matches a complete URL whose host name begins as text and ends as values."""


LITERAL = re.compile(r"/(?:[^{}?#]++(?<!//))?")
"""Matches a path sent as written: one slash first, and at most one last.

Possessive, so a path with a query is given up at once.
"""


def is_complete(url: str) -> bool:
    """Return whether `url` names its own scheme and host."""
    return url.lower().startswith(("http://", "https://"))


def is_sendable(host: str) -> bool:
    """Return whether a request could be sent to `host`.

    False unless it is an ``http`` or ``https`` URL with a host name. Also
    where its port is not a number up to 65535, it has a space in its host
    name or at an end, or it has a control character.
    """
    try:
        split = urlsplit(host)
        split.port  # Raises where it is not a number up to 65535.
    except ValueError:
        return False
    # `urlsplit` drops a tab or a newline, so the text is read as given.
    if host != host.strip() or any(
        char.isascii() and not char.isprintable() for char in host
    ):
        return False
    name = split.hostname or ""
    return is_complete(host) and bool(name) and " " not in name


def check_host(setting: str, host: str) -> str:
    """Return a client's or a component's host without its trailing slash.

    Parameters
    ----------
    setting
        What the host was given as, for the error.

    Raises
    ------
    `ConfigurationError`
        If `is_sendable` refuses it, or it has a query or a fragment. Also
        if it may hold a password with an unencoded ``/``.
    """
    check_late_password(setting, host)
    shown = hide_credentials(host)
    if not is_sendable(host):
        raise ConfigurationError(
            f"{setting} {shown!r} is not a URL such as "
            f"https://api.example.com",
        )
    if "?" in host or "#" in host:
        raise ConfigurationError(
            f"{setting} {shown!r} has a query or a fragment; set "
            f"QUERY_PARAMS or params= on the client instead",
        )
    return host.rstrip("/")


def fill_address(
    prefix: PathTemplate,
    path:   str,
    bound:  Mapping[str, object],
    values: Mapping[str, object],
) -> str:
    """Return one path beneath `prefix`, or a complete URL, filled in.

    A complete URL is not joined to `prefix`. Only what comes before the
    query may hold placeholders, and the rest is returned as given.

    Parameters
    ----------
    bound
        Values a component or client holds. One nothing names is ignored.
    values
        Values given for this path, winning over `bound`.

    Raises
    ------
    `DefinitionError`
        If the path is malformed, repeats a placeholder, or shares one with
        `prefix`, or if a relative path has one in its query or fragment.
    `RequestValidationError`
        If `values` names no placeholder of the path, or a placeholder has
        no value, or a value for a port, or for the end of a host name
        written in the path, holds ``@``.
    """
    if (prefix.template == "/" and not prefix.params
            and type(bound) is dict and not bound
            and type(values) is dict and not values
            and type(path) is str and LITERAL.fullmatch(path)):
        return path
    start = re.search("[?#]", path)
    at    = len(path) if start is None else start.start()
    try:
        filled = _fill_path(prefix, path[:at], path, bound, values)
    except (DefinitionError, RequestValidationError) as exc:
        credentials = USER_INFORMATION.match(path)
        if credentials is None or credentials.end() <= at:
            raise
        # The cut fell inside the password, so the text shows part of it.
        raise type(exc)(
            f"path {hide_credentials(path)!r} cannot be filled in; "
            f"percent-encode its user name and password",
        ) from None
    return filled + path[at:]


def _fill_path(
    prefix:  PathTemplate,
    address: str,
    path:    str,
    bound:   Mapping[str, object],
    values:  Mapping[str, object],
) -> str:
    """Return `address`, the part of `path` before its query, filled in."""
    if is_complete(address):
        names    = PathTemplate.parse(address).params  # for its checks
        template = PathTemplate(address, names)
    else:
        check_query(path)  # `parse` is given only the address
        template = prefix.join(PathTemplate.parse(address))

    unknown = sorted(values.keys() - template.params)
    if unknown:
        listed   = ", ".join(unknown)
        declared = ", ".join(sorted(template.params)) or "none"
        raise RequestValidationError(
            f"path {hide_credentials(template.template)!r} has no "
            f"placeholder(s) {listed}; it declares: {declared}",
        )
    given  = {**bound, **values}
    filled = template.render(given)
    # An "@" there ends a user name, and the host is whatever follows it.
    for part, pattern in (("port", PORT), ("host name", HOST_END)):
        found = pattern.match(template.template)
        if found and "@" in PathTemplate(found[1]).render(given):
            raise RequestValidationError(
                f"path {hide_credentials(template.template)!r} cannot be "
                f"filled in: a {part} cannot hold '@'",
            )
    return filled
