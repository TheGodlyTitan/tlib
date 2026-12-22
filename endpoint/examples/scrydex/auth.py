"""Holds the two headers every Scrydex request is signed with."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from endpoint import ConfigurationError

if TYPE_CHECKING:
    from endpoint import Request


__all__ = (
    "ScrydexAuth",
)


@dataclass(frozen=True, slots=True)
class ScrydexAuth:
    """Sends the API key and the team ID together.

    An auth and not a default header, so that neither follows a redirect
    to another host.
    """

    key:     str = field(repr=False)
    team_id: str

    def __post_init__(self) -> None:
        if not self.key or not self.team_id:
            raise ConfigurationError("Scrydex needs a key and a team ID")

    def apply(self, request: Request) -> Request:
        """Return `request` carrying both headers."""
        return request.with_headers({
            "X-Api-Key": self.key, "X-Team-ID": self.team_id,
        })
