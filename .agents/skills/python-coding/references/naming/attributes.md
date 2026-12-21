# Class Attribute Case: Full Standard

When a class attribute is `lowercase` and when it's `UPPERCASE`.

This standard is about **case**. Whether the name also takes a leading underscore is covered by
`references/naming/visibility.md`, and the two are decided separately: `_BURST_WINDOW` is a class-private
shared value, and both halves of that name were chosen by a different rule.

Checked by `scripts/check_naming.py` as `CAS001`–`CAS006`.

## Contents
- Core principle
- Rule 1: Per-object state is lowercase (CAS001)
- Rule 2: Class-level values are UPPERCASE and marked `ClassVar` (CAS002, CAS003)
- Rule 3: A subclass override stays UPPERCASE
- Rule 4: Use `Final` only for values nothing overrides (CAS004)
- Rule 5: A bare declaration means "subclasses must set this" (CAS005)
- Rule 6: Don't shadow a type's name (CAS006)
- Quick reference
- Enums

## Core Principle

> Could two objects of this class ever hold different values for it?
>
> - **Yes** → `lowercase`. It belongs to each object.
> - **No** → `UPPERCASE`. It belongs to the class.

A quick check: if you know the value while writing the class, it's `UPPERCASE`.

## Rule 1: Per-object state is lowercase

Fields, attributes set in `__init__`, and resources bound to a client are all lowercase.

```python
class PokemonCardModel(ScrydexModel):
    name: str            # differs per card
    hp: int

class Namespace:
    _cards: CardsResource[CardT]   # each namespace builds its own
```

`self.NAME = ...` is the contradiction CAS001 catches: anything assigned per object is per-object
state, however constant it looks from inside one object.

## Rule 2: Class-level values are UPPERCASE and marked `ClassVar`

`UPPERCASE` tells the reader the value is shared. `ClassVar` tells Python and type checkers the same thing.

```python
class RateLimiter:
    REQUESTS_PER_SECOND: ClassVar[int] = 10
```

On Pydantic models and dataclasses, `ClassVar` is **required**. Without it, an `UPPERCASE` name still
becomes a validated, serialized field.

The two halves are checked separately, and each one is reported against the other:

- A `ClassVar`/`Final` attribute spelled lowercase → `CAS002`. Rename it, or drop the annotation if
  the value really does differ per object.
- An `UPPERCASE` attribute with no `ClassVar`/`Final` → `CAS003`. Add the annotation.

## Rule 3: A subclass override stays UPPERCASE

Overriding a value doesn't make it per-object, because every object of the subclass still shares it.

```python
class BulkRateLimiter(RateLimiter):
    REQUESTS_PER_SECOND = 50
```

No check: a subclass that re-spells the name lowercase has created a *different* attribute, which no
static tool can tell from an unrelated field.

## Rule 4: Use `Final` only for values nothing overrides

`Final` blocks reassignment, overrides included. Use it for true constants and `ClassVar` for
anything subclasses set.

```python
class Paginator:
    MAX_PAGE_SIZE: Final = 100
```

A subclass assigning a `Final` attribute is `CAS004`. The fix is on the base: `ClassVar[T]`.

## Rule 5: A bare declaration means "subclasses must set this"

An annotation with no value creates no attribute. It is only for values every subclass has to supply.

```python
class Namespace:
    CARD_MODEL: ClassVar[type[Any]]          # required

class LorcanaNamespace(Namespace):
    CARD_MODEL = LorcanaCard
```

`CAS005` names each leaf subclass that never supplies one, because reading it there raises
`AttributeError`. Intermediate bases are exempt — passing the requirement down is the point.

## Rule 6: Don't shadow a type's name

An `UPPERCASE` attribute must not reuse the name of an enum or class it holds. `TCG: ClassVar[TCG]`
makes `TCG` mean the member inside the class body. Pick a name for the role instead, such as
`GAME: ClassVar[TCG]`. That is `CAS006`.

A *lowercase* field may share its type's spelling (`date: date`) — the annotation is evaluated before
the name is bound, and the shadowing is confined to the class body.

## Quick Reference

| Attribute | Case | Annotation |
|---|---|---|
| Model field / instance attribute | `lowercase` | `name: str` |
| Shared value, subclasses may override | `UPPERCASE` | `NAME: ClassVar[T] = ...` |
| Shared value, subclasses must set | `UPPERCASE` | `NAME: ClassVar[T]` |
| Shared value, never overridden | `UPPERCASE` | `NAME: Final = ...` |

## Enums

Enum members are `UPPERCASE` by language convention and must **not** be annotated, since an
annotation turns a member into a plain class attribute. Enum classes are outside this standard, and
the case checks skip them (anything deriving from `Enum`, `StrEnum`, `IntEnum`, `Flag`, or a
package class that does).

```python
class Rarity(StrEnum):
    COMMON = "common"        # a member, not a ClassVar
```
