from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, replace
from urllib.parse import parse_qsl, urlsplit

from endpoint.errors import ConfigurationError
from endpoint.messages import name_text

from .base import check_credential

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "ApiKeyAuth",
)


@dataclass(frozen=True, slots=True)
class ApiKeyAuth:
    """Sends an API key in a header or as a query parameter.

    Attributes
    ----------
    name : `str`
        The header or query-parameter name the API reads the key from.
    location : `str`
        Either ``header`` or ``query``.

    Raises
    ------
    `ConfigurationError`
        If the key is empty or is `None`, bytes or a masked secret rather
        than text, or `location` is neither ``header`` nor ``query``.
    """

    key:      str
    name:     str = "X-Api-Key"
    location: str = "header"

    def __post_init__(self) -> None:
        if not self.key:
            raise ConfigurationError("ApiKeyAuth was given an empty key")
        check_credential("ApiKeyAuth", "key", self.key)
        if self.location not in ("header", "query"):
            raise ConfigurationError(
                f"ApiKeyAuth location must be 'header' or 'query', got "
                f"{self.location!r}",
            )
        # `urlencode` would write an enum member as ``Class.MEMBER``.
        object.__setattr__(self, "name", name_text(self.name))

    def apply(self, request: Request) -> Request:
        """Return `request` carrying the key where `location` names.

        It replaces a parameter or header of the same name. A URL whose own
        query already names the parameter keeps it, since some APIs put the
        caller's key in the links they return.
        """
        if self.location == "header":
            return request.with_headers({self.name: self.key})
        query = urlsplit(request.url).query
        if self.name in dict(parse_qsl(query, keep_blank_values=True)):
            return request
        params = [pair for pair in request.params if pair[0] != self.name]
        return replace(request, params=(*params, (self.name, self.key)))

    def __repr__(self) -> str:
        return f"ApiKeyAuth(key='***', name={self.name!r})"
