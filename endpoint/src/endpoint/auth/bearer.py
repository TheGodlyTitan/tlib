from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from endpoint.errors import ConfigurationError

from .base import check_credential

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "BearerAuth",
)


@dataclass(frozen=True, slots=True)
class BearerAuth:
    """Sends a token as ``Authorization: Bearer <token>``.

    Attributes
    ----------
    scheme : `str`
        The scheme word before the token, for an API that spells it
        something other than ``Bearer``.

    Raises
    ------
    `ConfigurationError`
        If the token is empty, or is `None`, bytes or a masked secret
        rather than text.
    """

    token:  str
    scheme: str = "Bearer"

    def __post_init__(self) -> None:
        if not self.token:
            raise ConfigurationError("BearerAuth was given an empty token")
        check_credential("BearerAuth", "token", self.token)

    def apply(self, request: Request) -> Request:
        """Return `request` with its authorization header set."""
        return request.with_headers({
            "Authorization": f"{self.scheme} {self.token}",
        })

    def __repr__(self) -> str:
        return f"BearerAuth(token='***', scheme={self.scheme!r})"
