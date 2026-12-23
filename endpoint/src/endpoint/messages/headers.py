from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import Mapping

if TYPE_CHECKING:
    from collections.abc import Iterator


__all__ = (
    "merge_headers",
    "Headers",
)


class Headers(Mapping[str, str]):
    """Response headers, looked up without regard to case.

    Iterating yields lowercase names.
    """

    __slots__ = ("_items",)

    def __init__(self, items: Mapping[str, str]) -> None:
        self._items = {name.lower(): value for name, value in items.items()}

    def __getitem__(self, name: str) -> str:
        return self._items[name.lower()]

    def __iter__(self) -> Iterator[str]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:
        return repr(self._items)


def merge_headers(
    base:  Mapping[str, str | None],
    extra: Mapping[str, str | None],
) -> dict[str, str]:
    """Return `extra` merged over `base`, names compared without case.

    A name either mapping repeats in another case is kept once, with the
    last spelling and value. One whose last value is `None` is left out.
    """
    pairs  = (*base.items(), *extra.items())
    merged = {name.lower(): (name, value) for name, value in pairs}
    return {
        name: value for name, value in merged.values() if value is not None
    }
