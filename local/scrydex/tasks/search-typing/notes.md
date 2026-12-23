# Search Typing

How search filters are typed in `scrydex.query`, so end users get autocompletion
and type-checker errors for invalid filters before a request is ever made.

## Goals

- One query class per domain resource (e.g. `GundamCardQuery`), built by the EU
  and passed to `search_cards(...)`.
- Every filterable field is discoverable in the IDE.
- A filter is either the field's own value (exact match) or a `SearchTerm` built
  by a helper (`startswith`, `has_any`, `between`, ...).
- The type checker rejects helpers that make no sense for a field, e.g.
  `converted_cost=startswith("3")`.
- No new runtime dependencies (`typing_extensions` is already pulled in by
  pydantic).

## Overview

| Piece | Type | Role |
|---|---|---|
| `SearchTerm[T]` | frozen, slotted, covariant generic dataclass | One condition, not yet bound to a field |
| `Op` | `StrEnum` | The comparison, and how many operands it takes |
| Helpers | functions returning `SearchTerm[...]` | The only way EUs build terms |
| `Term[T]` | type alias, `T \| SearchTerm[T]` | What a single field accepts |
| `<Domain><Resource>Params` | `TypedDict, total=False` | Every field a query may narrow on |
| `<Domain><Resource>Query` | class, `**filters: Unpack[Params]` | What the EU builds and passes to search |

## Params: `TypedDict` with `total=False`

```python
class GundamCardParams(TypedDict, total=False):
    """Every field of `GundamCard` a query may narrow on."""

    id:                   Term[str]
    name:                 Term[str]
    type:                 Term[CardType]
    rarity:               Term[Rarity]
    converted_cost:       Term[int]
    colors:               Term[Color] | list[Color]
    release_date:         Term[date]
    expansion:            GundamExpansionParams | SearchTerm[GundamExpansionParams]
    effects:              SearchTerm[str]
    fetched_at:           Term[datetime]
    ...
```

### Why `TypedDict`

- **Absent means "not filtering".** With `total=False`, a missing key is
  different from a key set to `None`. A dataclass or Pydantic model needs `None`
  defaults on every field, so it can't tell "not filtering on this" apart from
  "filter where this is null".
- **Works with `Unpack`.** The query class gets full autocompletion and type
  checking without repeating every parameter (see [Query class](#query-class)).
- **Fits the helper style.** Field descriptors (`GundamCard.name.startswith(...)`)
  were considered and rejected. They need more machinery and conflict with the
  wrapper-helper API.

### Fields that only take a `SearchTerm`

Fields where an exact match is meaningless (`effects`, `images`, `variants`)
are typed `SearchTerm[...]` alone, with no bare value.

## `SearchTerm`

```python
from dataclasses import dataclass
from typing import Generic, TypeVar

T_co = TypeVar("T_co", covariant=True)


@dataclass(frozen=True, slots=True)
class SearchTerm(Generic[T_co]):
    """One condition, with no field bound to it yet.

    Attributes
    ----------
    op : `Op`
        The comparison asked for.
    values : `tuple[T_co, ...]`
        The operands, in the order the helper took them. Empty for
        `Op.EXISTS` and `Op.MISSING`, two for `Op.BETWEEN`, and one for
        every other comparison.
    """

    op: Op
    values: tuple[T_co, ...] = ()

    def __post_init__(self) -> None:
        expected = self.op.arity
        if expected is not None and len(self.values) != expected:
            raise ValueError(
                f"{self.op} takes {expected} operand(s), got {len(self.values)}"
            )
```

On Python 3.12+ this can be written `class SearchTerm[T]:`, and variance is
inferred.

### Why generic

The type parameter goes into `values`, so it's checked rather than decorative.
With it, `Term[int]` accepts `between(1, 5)` (a `SearchTerm[int]`) but rejects
`startswith("3")` (a `SearchTerm[str]`).

### Why covariant

- `exists()` and `missing()` have no operand, so they return `SearchTerm[Never]`.
  Covariance makes a `SearchTerm[Never]` assignable to every `SearchTerm[T]`, so
  these two helpers work on any field without overloads.
- It's safe: the dataclass is frozen and nothing writes a `T` into it after
  construction.

## `Op` and arity

Each `Op` declares how many operands it takes. `SearchTerm.__post_init__`
enforces it, so a malformed term fails when it's built, not later when the
query is compiled.

```python
class Op(StrEnum):
	EQ			= "eq"
	STARTSWITH	= "startswith"
	HAS_ANY		= "has_any"
	HAS_ALL		= "has_all"
	BETWEEN		= "between"
	EXISTS		= "exists"
	MISSING		= "missing"

	@property
	def arity(self) -> int | None:
		"""Operand count, or ``None`` for any number."""
		...
```

| Op | Arity |
|---|---|
| `EXISTS`, `MISSING` | 0 |
| `BETWEEN` | 2 |
| `HAS_ANY`, `HAS_ALL` | `None` (one or more) |
| everything else | 1 |

The helpers always pass the right count. The check is there for maintainers
and anyone who builds a `SearchTerm` by hand.

## Helpers

```python
T = TypeVar("T")

def exists() -> SearchTerm[Never]:
    return SearchTerm(Op.EXISTS)

def missing() -> SearchTerm[Never]:
    return SearchTerm(Op.MISSING)

def startswith(prefix: str) -> SearchTerm[str]:
    return SearchTerm(Op.STARTSWITH, (prefix,))

def has_any(*values: T) -> SearchTerm[T]:
    return SearchTerm(Op.HAS_ANY, values)

def has_all(*values: T) -> SearchTerm[T]:
    return SearchTerm(Op.HAS_ALL, values)

def between(low: T, high: T) -> SearchTerm[T]:
    return SearchTerm(Op.BETWEEN, (low, high))
```

The helpers' return types decide which fields each one is valid on. The query
layer stays free of bitwise operators (`&`, `|`, `~`), in line with the
simple-query-building rule.

## `Term[T]` alias

```python
type Term[T] = T | SearchTerm[T]               # 3.12+

# older versions
T = TypeVar("T")
Term: TypeAlias = Union[T, SearchTerm[T]]
```

## Multi-valued fields

The default for multi-valued fields (colors, zones, traits, types) is a plain
list, with `has_any`/`has_all` for the other match modes. Their params entries
must allow the list explicitly:

```python
colors: Term[Color] | list[Color]
```

**Open question:** decide what a single bare value means on these fields
(probably "contains"), and document it.

## Query class

```python
class GundamCardQuery:
    def __init__(self, **filters: Unpack[GundamCardParams]) -> None: ...
```

```python
query = GundamCardQuery(
    name=startswith("Char"),
    colors=[Color.RED, Color.BLUE],
    converted_cost=between(2, 4),
    release_date=exists(),
)
cards = await client.gundam.search_cards(query)
```

`Unpack` lives in `typing` from 3.11 (PEP 692 `**kwargs` use is official in
3.12). On older versions, import it from `typing_extensions`.

## Guardrails

### Params can drift from the model

Type checkers can't derive a `TypedDict` from a Pydantic model, so the two are
maintained by hand. A test keeps them in sync:

```python
def test_gundam_card_params_match_model():
    params = set(GundamCardParams.__annotations__)
    fields = set(GundamCard.model_fields)
    assert params <= fields, f"Unknown filter fields: {params - fields}"
```

A renamed model field then fails CI, instead of silently becoming a filter that
matches nothing.

### Numeric-looking string fields

`cost`, `level`, `attack_points` and `hit_points` are `str` (the API can send
non-numeric values such as `"-"`). `between` won't type-check on them.

**Open question:** do any of these need range queries? If so, add a numeric
twin field the way `converted_cost` pairs with `cost`.

## Compatibility

| Feature | Minimum | Fallback |
|---|---|---|
| `Never` | 3.11 | `typing_extensions.Never` |
| `Unpack` for `**kwargs` | 3.11 (3.12 official) | `typing_extensions.Unpack` |
| `type` alias / `class X[T]` | 3.12 | `TypeVar` + `TypeAlias` |
| `slots=True` with `Generic` | 3.10 | none needed |