from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from endpoint import Request


__all__ = (
    "ScrydexAuth",
)


@dataclass(frozen=True, slots=True)
class ScrydexAuth:
    """Signs a request with the API key and the team ID."""

    api_key: str = field(repr=False)
    team_id: str = field(repr=False)

    def apply(self, request: Request) -> Request:
        """Return `request` carrying both credentials."""
        return request.with_headers({
            "X-Api-Key": self.api_key,
            "X-Team-ID": self.team_id,
        })
