"""Holds a recorded call's headers, found whatever case names them."""
from __future__ import annotations
from collections.abc import ItemsView, KeysView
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

    def keys(self) -> KeysView[str]:  # type: ignore[override]
        """Return the names, a test for one ignoring case."""
        return KeysView(self)

    def items(self) -> ItemsView[str, str]:  # type: ignore[override]
        """Return the pairs, a test for one ignoring the name's case."""
        return ItemsView(self)

    def copy(self) -> SentHeaders:
        """Return a copy that ignores case too."""
        return SentHeaders(self)

    def pop(self, name: str, *default: Any) -> Any:
        """Remove and return the value sent under `name` in any case."""
        return super().pop(self.spelling(name), *default)

    def spelling(self, name: Any) -> Any:
        """Return `name` as it was sent, or unchanged if it was not."""
        if not isinstance(name, str) or super().__contains__(name):
            return name
        wanted = name.lower()
        return next((key for key in self if key.lower() == wanted), name)
