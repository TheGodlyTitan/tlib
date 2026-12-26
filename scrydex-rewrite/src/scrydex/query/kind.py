from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, datetime
from enum import Enum, auto

from pydantic import AnyUrl

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "Kind",
)


class Kind(Enum):
    """What sort of value a model's field holds."""

    TEXT    = auto()
    NUMBER  = auto()
    BOOLEAN = auto()
    DATE    = auto()
    MOMENT  = auto()
    OTHER   = auto()

    @classmethod
    def of(cls, annotation: Any) -> Kind:
        """Return the kind an unwrapped annotation stands for."""
        if not isinstance(annotation, type):
            return cls.OTHER
        for types, kind in KINDS:
            if issubclass(annotation, types):
                return kind
        return cls.OTHER


KINDS = (
    # A `bool` is an `int`, and a `datetime` a `date`.
    (bool,          Kind.BOOLEAN),
    ((int, float),  Kind.NUMBER),
    (datetime,      Kind.MOMENT),
    (date,          Kind.DATE),
    ((str, AnyUrl), Kind.TEXT),
)
"""The types of each kind. The first match counts."""
