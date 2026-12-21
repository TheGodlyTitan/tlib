"""The clause tree as the API's ``q`` parameter.

A closed vocabulary renders exact and a bare `str` renders loose, which
is the whole difference between the two: ``rarity:Rare`` is a substring
match that most of Pokemon's rarities satisfy, while ``!rarity:"Rare"``
is the one the caller meant. An enum member is the SDK knowing the
vocabulary is closed, so it gets the ``!``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, datetime
from enum import Enum

from scrydex.errors import QueryError

from .terms import (
    Clause,
    Op,
)

if TYPE_CHECKING:
    from typing import Any
    from .terms import Node


__all__ = (
    "to_q",
)


# docs/api-endpoints.md records the API limitations behind LOCAL_ONLY.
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

METACHARS = frozenset('+-&|!(){}[]^~*?:\\/"')
"""Every character this syntax reads rather than matches.

Quoting is what turns one of them back into a literal, so a value
carrying any is quoted whole. Without that, ``contains("Pikachu*")``
would be a prefix wildcard against the API and eight literal characters
locally, and a value holding ``:`` would be refused.
"""


def to_q(node: Node) -> str:
    """Return the clause tree as a ``q`` value.

    Clauses are rendered and then sorted, so two equal queries built in
    different orders produce one string and therefore one cache key.
    Space-separated terms are an AND in this syntax, so the order
    carries nothing the API reads.

    Raises
    ------
    `QueryError`
        If any clause uses a local-only operator.
    """
    return render(node)


def render(node: Node) -> str:
    """Join sorted AND clauses with spaces, including nested clauses."""
    if isinstance(node, Clause):
        return render_clause(node)

    return " ".join(sorted(render(child) for child in node.children))


def render_clause(clause: Clause) -> str:
    """Render a single field and comparison in Lucene syntax."""
    name   = clause.field.name
    op     = clause.term.op
    values = clause.term.values
    # An enum member means the vocabulary is closed, so the exact form
    # is the one that answers what the caller asked.
    marker = "!" if any(isinstance(v, Enum) for v in values) else ""

    if op in REFUSED:
        raise QueryError(REFUSED[op], field=name, value=values)

    match op:
        case Op.EQ:
            return f"{marker}{name}:{quote(values[0])}"
        case Op.EXACT:
            # Quoted whatever it holds: the `!` is what makes the match
            # exact, and the quotes are what stop a metacharacter inside
            # the value from widening it again.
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

    Whitespace makes a phrase and a metacharacter makes an operator, so
    either one forces the quotes on. A wildcard is appended by the
    caller, outside whatever this returns, so `startswith` still reaches
    the API as a wildcard rather than as a literal asterisk.

    Parameters
    ----------
    always : `bool`
        Force quotes even for a value with no whitespace or metacharacters.
    """
    rendered = text(value)
    if always or any(c.isspace() or c in METACHARS for c in rendered):
        escaped = rendered.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return rendered
