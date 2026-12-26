"""The clause tree as the API's ``q`` parameter.

An enum member renders exact, ``!rarity:Rare``, and a bare `str` loose,
``rarity:Rare``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, datetime
from enum import Enum

from scrydex.errors import QueryError

from .clause import Clause
from .op import Op

if TYPE_CHECKING:
    from typing import Any
    from .group import Node


__all__ = (
    "to_q",
    "REFUSED",
)


REFUSED = {
    Op.ANY_OF: (
        "the API answers the grouped form `field:(a OR b)` with HTTP 500; "
        "search one value at a time, or search local=True"
    ),
    Op.NONE_OF: (
        "the API answers the grouped form `-field:(a OR b)` with HTTP 500, "
        "and the exact negation `-!field:value` with HTTP 400; search "
        "local=True"
    ),
    Op.HAS_ALL: (
        "the API has no form for `has_all` at all, the way it has none "
        "for `any_of`; search local=True"
    ),  # style: ignore[trailing-comma] -- parens group a string
}
"""Why each local-only operator cannot be sent."""

METACHARS = frozenset('+-&|!(){}[]^~*?:\\/"<>=')
"""Characters this syntax reads rather than matches, unless quoted."""

RESERVED = frozenset({"AND", "OR", "NOT", "TO"})
"""Words this syntax reads as operators, unless quoted."""


def to_q(node: Node) -> str:
    """Return the clause tree as a ``q`` value.

    Clauses are sorted, so two equal queries built in different orders
    produce one string and therefore one cache key.

    Raises
    ------
    `QueryError`
        If any clause uses a local-only operator.
    """
    if isinstance(node, Clause):
        return render_clause(node)

    return " ".join(sorted(to_q(child) for child in node.children))


def render_clause(clause: Clause) -> str:
    """Render a single field and comparison in Lucene syntax."""
    name   = clause.field.name
    op     = clause.term.op
    values = clause.term.values
    marker = "!" if any(isinstance(v, Enum) for v in values) else ""

    if op in REFUSED:
        raise QueryError(REFUSED[op], field=name, value=values)

    match op:
        case Op.EQ:
            word   = text(values[0])
            always = not word or word in RESERVED
            return f"{marker}{name}:{quote(word, always=always)}"
        case Op.EXACT:
            return f"!{name}:{quote(values[0], always=True)}"
        case Op.STARTSWITH:
            return f"{name}:{quote(values[0])}*"
        case Op.ENDSWITH:
            return f"{name}:*{quote(values[0])}"
        case Op.CONTAINS:
            return f"{name}:*{quote(values[0])}*"
        case Op.GT:
            return f"{name}:{{{text(values[0])} TO *}}"
        case Op.GTE:
            return f"{name}:[{text(values[0])} TO *]"
        case Op.LT:
            return f"{name}:{{* TO {text(values[0])}}}"
        case Op.LTE:
            return f"{name}:[* TO {text(values[0])}]"
        case Op.BETWEEN:
            low, high = (text(v) for v in values)
            return f"{name}:[{low} TO {high}]"
        case Op.EXISTS:
            return f"{name}:*"
        case Op.MISSING:
            return f"-{name}:*"

    raise AssertionError(f"no Lucene form for {op}")


def text(value: Any) -> str:
    """Return a value as the API spells it in a query."""
    if isinstance(value, Enum):
        return str(value.value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def quote(value: Any, *, always: bool = False) -> str:
    """Quote a value that contains whitespace or Lucene metacharacters.

    Parameters
    ----------
    always : `bool`
        Quote whatever the value holds.
    """
    rendered = text(value)
    if always or any(c.isspace() or c in METACHARS for c in rendered):
        escaped = rendered.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return rendered
