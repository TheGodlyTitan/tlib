from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from .clause import Clause

if TYPE_CHECKING:
    from .op import Op


__all__ = (
    "Group",
    "Node",
)


@dataclass(frozen=True, slots=True)
class Group:
    """Clauses and nested groups combined with `Op.AND`."""

    op:       Op
    children: tuple[Node, ...]


type Node = Clause | Group
"""Either end of the clause tree, which both renderers walk."""
