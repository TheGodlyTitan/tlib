from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from base64 import b64encode

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "BasicAuth",
)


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
