"""Holds a recorded call's headers, found whatever case names them."""
from __future__ import annotations
from typing import Any


__all__ = (
    "SentHeaders",
)


class SentHeaders(dict[str, str]):
    """Sent headers, looked up without regard to case, spelled as sent.

    A `dict` in every other way, so it compares, copies and serialises as
    one. A lookup that ignored case only for some names would let
    ``assert "Authorization" not in headers`` pass for a sent header.
    """

    def __getitem__(self, name: str) -> str:
        return super().__getitem__(self.spelling(name))

    def __contains__(self, name: object) -> bool:
        return super().__contains__(self.spelling(name))

    def get(self, name: str, default: Any = None) -> Any:
        """Return the value sent under `name` in any case, or `default`."""
        return super().get(self.spelling(name), default)

    def spelling(self, name: Any) -> Any:
        """Return `name` as it was sent, or unchanged if it was not."""
        if not isinstance(name, str) or super().__contains__(name):
            return name
        wanted = name.lower()
        return next((key for key in self if key.lower() == wanted), name)
