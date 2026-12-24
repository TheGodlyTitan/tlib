from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from base64 import b64encode

from endpoint.errors import ConfigurationError

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "BasicAuth",
)


@dataclass(frozen=True, slots=True)
class BasicAuth:
    """Sends a username and password as HTTP basic authentication.

    Raises
    ------
    `ConfigurationError`
        If the username contains a colon, which a server would read as the
        start of the password.
    """

    username: str
    password: str

    def __post_init__(self) -> None:
        if ":" in self.username:
            raise ConfigurationError(
                "BasicAuth was given a username containing a colon, which "
                "basic authentication cannot carry",
            )

    def apply(self, request: Request) -> Request:
        """Return `request` with its basic authorization header set."""
        pair    = f"{self.username}:{self.password}".encode()
        encoded = b64encode(pair).decode("ascii")
        return request.with_headers({"Authorization": f"Basic {encoded}"})

    def __repr__(self) -> str:
        # The username too: many APIs take their key as it.
        return "BasicAuth(username='***', password='***')"
