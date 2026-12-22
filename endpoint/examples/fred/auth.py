"""Holds the credential used when a FRED client was given no key."""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import ConfigurationError

if TYPE_CHECKING:
    from endpoint import Request


__all__ = (
    "MissingKey",
)


class MissingKey:
    """Refuses a call that needs a key, before anything is sent."""

    def apply(self, request: Request) -> Request:
        """Raise `ConfigurationError`."""
        raise ConfigurationError(
            f"{request} needs a FRED key; pass one as FRED(api_key=...)",
        )
