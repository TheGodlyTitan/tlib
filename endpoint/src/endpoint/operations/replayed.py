from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import Iterator

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "ReplayedIterator",
)


class ReplayedIterator(Iterator[object]):
    """An iterator that can be read again once it has been read to its end.

    Iterating it again then gives the same items. Until then it goes on
    from where it was left, and it has every attribute of its source.
    """

    def __init__(self, source: Iterator[object]) -> None:
        self.kept: list[object] = []

        self.source   = source
        self.position = 0
        self.is_spent = False

    def __iter__(self) -> ReplayedIterator:
        if self.is_spent:
            self.position = 0
        return self

    def __next__(self) -> object:
        if self.position == len(self.kept):
            if self.is_spent:
                raise StopIteration
            try:
                self.kept.append(next(self.source))
            except StopIteration:
                self.is_spent = True
                raise
        self.position += 1
        return self.kept[self.position - 1]

    def __getattr__(self, name: str) -> Any:
        return getattr(self.source, name)
