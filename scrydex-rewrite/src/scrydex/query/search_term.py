from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from enum import Enum

from .op import MODE_STABLE, Op

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "SearchTerm",
    "is_mode_stable",
)


@dataclass(frozen=True, slots=True)
class SearchTerm:
    """One condition, with no field bound to it yet.

    Attributes
    ----------
    op : `Op`
        The comparison asked for.
    values : `tuple[Any, ...]`
        The operands, in the order the helper took them.
    """

    op:     Op
    values: tuple[Any, ...] = ()


def is_mode_stable(term: SearchTerm) -> bool:
    """Return whether a term's two renderings ask the same question.

    For `Op.EQ` it depends on the value: an enum member renders exact on
    both sides, and a bare `str` loose.
    """
    if term.op is Op.EQ:
        return bool(term.values) and all(
            isinstance(value, Enum) for value in term.values
        )
    return term.op in MODE_STABLE
