"""Holds the authentication contract and the three built-in schemes.

An auth object applies credentials to a request and nothing else. It does
not decide what an authenticated caller may do, which is the API's
business, and it never follows a request past the origin it was
configured for.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol
from dataclasses import dataclass
from urllib.parse import urlsplit
from base64 import b64encode

from .errors import ConfigurationError

if TYPE_CHECKING:
    from .request import Request


__all__ = (
    "CREDENTIAL_HEADERS",
    "DEFAULT_PORTS",
    "same_origin",
    "ApiKeyAuth",
    "BearerAuth",
    "BasicAuth",
    "origin_of",
    "NoAuth",
    "Auth",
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


@runtime_checkable
class Auth(Protocol):
    """Applies credentials to a request.

    An SDK may supply any object satisfying this, so a scheme the
    framework does not ship needs no inheritance.
    """

    def apply(self, request: Request) -> Request:
        """Return `request` carrying this scheme's credentials."""
        ...


@dataclass(frozen=True, slots=True)
class NoAuth:
    """Applies nothing, for an operation or client that needs no credential."""

    def apply(self, request: Request) -> Request:
        """Return `request` unchanged."""
        return request


@dataclass(frozen=True, slots=True)
class BearerAuth:
    """Sends a token as ``Authorization: Bearer <token>``.

    Attributes
    ----------
    scheme : `str`
        The scheme word before the token, for an API that spells it
        something other than ``Bearer``.
    """

    token:  str
    scheme: str = "Bearer"

    def __post_init__(self) -> None:
        if not self.token:
            raise ConfigurationError("BearerAuth was given an empty token")

    def apply(self, request: Request) -> Request:
        """Return `request` with its authorization header set."""
        return request.with_headers({
            "Authorization": f"{self.scheme} {self.token}",
        })

    def __repr__(self) -> str:
        return f"BearerAuth(token='***', scheme={self.scheme!r})"


@dataclass(frozen=True, slots=True)
class ApiKeyAuth:
    """Sends an API key in a header or as a query parameter.

    Attributes
    ----------
    name : `str`
        The header or query-parameter name the API reads the key from.
    location : `str`
        Either ``header`` or ``query``.
    """

    key:      str
    name:     str = "X-Api-Key"
    location: str = "header"

    def __post_init__(self) -> None:
        if not self.key:
            raise ConfigurationError("ApiKeyAuth was given an empty key")
        if self.location not in ("header", "query"):
            raise ConfigurationError(
                f"ApiKeyAuth location must be 'header' or 'query', got "
                f"{self.location!r}",
            )

    def apply(self, request: Request) -> Request:
        """Return `request` carrying the key where `location` names."""
        if self.location == "header":
            return request.with_headers({self.name: self.key})
        return request.with_params([(self.name, self.key)])

    def __repr__(self) -> str:
        return f"ApiKeyAuth(key='***', name={self.name!r})"


@dataclass(frozen=True, slots=True)
class BasicAuth:
    """Sends a username and password as HTTP basic authentication."""

    username: str
    password: str

    def apply(self, request: Request) -> Request:
        """Return `request` with its basic authorization header set."""
        pair    = f"{self.username}:{self.password}".encode()
        encoded = b64encode(pair).decode("ascii")
        return request.with_headers({"Authorization": f"Basic {encoded}"})

    def __repr__(self) -> str:
        return f"BasicAuth(username={self.username!r}, password='***')"
