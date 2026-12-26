"""What routing asks of a clause tree."""
from __future__ import annotations
from typing import TYPE_CHECKING

from .build import EXPANSION_ID
from .clause import Clause
from .op import LOCAL_ONLY, Op
from .operands import suits
from .search_term import is_mode_stable

if TYPE_CHECKING:
    from .group import Node


__all__ = (
    "stable",
    "local_only",
    "bound",
)


def stable(node: Node) -> bool:
    """Return whether every clause is mode-stable, with values that suit its
    field.
    """
    if isinstance(node, Clause):
        return is_mode_stable(node.term) and suits(node.field, node.term)
    return all(stable(child) for child in node.children)


def local_only(node: Node) -> bool:
    """Return whether any clause uses a local-only operator."""
    if isinstance(node, Clause):
        return node.term.op in LOCAL_ONLY
    return any(local_only(child) for child in node.children)


def bound(node: Node) -> frozenset[str] | None:
    """Return the expansion IDs an AND tree confines its matches to, or
    `None` if nothing bounds them.
    """
    if isinstance(node, Clause):
        if node.field.path != EXPANSION_ID:
            return None
        if node.term.op is Op.EXACT:
            return frozenset({str(node.term.values[0])})
        if node.term.op is Op.ANY_OF:
            return frozenset(str(value) for value in node.term.values)
        return None

    found: frozenset[str] | None = None
    for child in node.children:
        ids = bound(child)
        if ids is not None:
            found = ids if found is None else found & ids
    return found
