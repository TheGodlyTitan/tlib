---
name: icollect-typing
description: >
  Type conventions for iCollect: nominal ID classes, `type` aliases,
  PEP 695 generics, nullability and unions, accepted-versus-returned
  types, `ClassVar` constants, enum bases and column bridges, and
  where `Any` is allowed. Use on every coding task that writes or
  changes Python, since all code carries annotations: new or edited
  signatures, attributes, aliases, generics, model columns, and
  signature reviews.
---

# iCollect Typing

Annotations let a static checker catch a wrong ID or a missing `None`.
Every rule below serves that.

## Scope

**Surface:** every annotation in the package. A signature, an attribute,
a `type` alias, a generic parameter, a `ClassVar`, a model column.

**Owns:** what an annotation says. Which type is correct for a value,
how precise it has to be, and which form the type is written in.

**Does not own:**

- The import block and the `TYPE_CHECKING` guard, including which
  annotation-only names go inside it and the discord.py slash command
  exception.
- How a type is written inside a docstring, including backticks and the
  `|` form, and the docstring on a type alias.
- Column alignment as a general convention. This skill states it for
  alias groups only, where a group of related types reads as a table.
  Alignment elsewhere is owned by nothing yet.

## Workflow

1. Read the surrounding module and the signature you are writing or
   changing.
2. Apply **Precision** and **Signatures** to every annotation.
3. If the task declares an alias or generic, adds a model column or
   enum, or writes class configuration, read the matching file under
   **References**.
4. Run the script, then the checklist.

## Precedence

1. **Correct at runtime.** discord.py resolves slash command parameter
   annotations at class definition time, and SQLAlchemy resolves
   `Mapped[...]` when mappers configure. A type that must exist at
   runtime beats a tidier deferred one.
2. **Distinguishable to a static checker.** The reason the ID classes
   exist.
3. **These rules.**
4. **Consistency with the surrounding module.**

## Runtime

Python 3.14, and annotations are strings rather than objects because
every module defers them. Runtime code that needs the real object calls
`typing.get_type_hints` or `annotationlib`, never `eval`.

## Precision

Annotate the most specific declared type that matches the use. A general
type where a specific one exists throws away what a checker could have
caught, and tells the next reader less than the code already knows.

- **An entity ID is its own ID type, never `str`.** A mapping keyed by a
  card ID is `dict[CardID, float]`.
- **An enum member is its own enum, never `Enum` or its storage type.** A
  rarity is `CardRarity`.
- **A parsed value is the type it parsed into.** Once a Pydantic model
  has validated a content file, its IDs are known: annotate them
  nominally.

Precision is not a licence to invent a type. If no declared type matches
the value, the general one is correct.

**One exception, the database models.** A column states the type of the
mapped attribute, which is the storage type for a plain column. See
`references/models-and-enums.md`.

## Signatures

### Nullability and Unions

- **`X | None`, never `Optional[X]`.**
- **`X | Y`, never `Union[X, Y]`.** Generated Alembic revision headers
  keep their template `Union`; don't edit them by hand.

### Builtin Generics

Use `list[Card]`, `dict[str, int]`, `tuple[CardID, PrintID]` and
`frozenset[str]`. Never import `List`, `Dict`, `Tuple` or `Set`.

### Return Types

Every function gets one, including `-> None`. Private helpers and
decorator factories are not an exemption; annotate a new one regardless
of whether it is private.

### Parameters and Returns

Accept the widest type, return the concrete one. The asymmetry is
deliberate.

- **A parameter takes the least it needs.** `Sequence`, `Iterable` or
  `Mapping` when the body only iterates or looks up.
- **A return type is concrete.** `list`, `dict`, `tuple`, `frozenset`.
- **A parameter the body stores or mutates keeps the concrete type**,
  since the caller is handing over ownership.

```python
def build(self, prints: Sequence[Print]) -> list[CardID]:
```

### Empty Collections

A collection return is `[]` or `{}` when empty, never `None`. A single
lookup returns `Model | None`.

## Entity IDs

### Nominal Classes

`ContentID` is a real `str` subclass, and `SeriesID`, `ExpansionID`,
`SetID`, `CardID` and `PrintID` subclass it. They are plain strings at
runtime and nominally distinct types to a checker, so passing a `SetID`
where a `CardID` is expected is an error rather than silently accepted.

```python
class ContentID(str):
    __slots__ = ()


class CardID(ContentID):
    """A card's unique identifier."""
```

**Never redefine one as `type CardID = str`.** That throws away the only
thing they are for.

**An ID subclass adds a name and nothing else.** No properties that parse
structure out of the string, such as reading a card's expansion from its
own prefix. An earlier ID hierarchy did that and proved fragile; read the
field from the row or the cached object instead.

`ContentID` carries `__get_pydantic_core_schema__`, so a nominal ID is a
valid Pydantic field type with no extra work at the declaration site.

### Non-Content IDs

Three IDs are aliases, because none of them is a plain string to
subclass:

```python
type CopyID   = uuid.UUID
type PlayerID = str | int  # Matches discord Snowflake typing
type ItemID   = str
```

### Where They Apply

Every value that holds a known entity ID is annotated with that
entity's ID type. Two places are different, each for its own reason:

- **A database model column** states the mapped attribute's type, so an
  ID column is the storage type. See `references/models-and-enums.md`.
- **A raw mapping read from YAML** holds no known IDs yet, so it stays
  `dict[str, Any]` until a model parses it. The parsed model annotates
  nominally.

## Any

`Any` is allowed only where the data genuinely has no type yet:

- **Unvalidated external data.** `dict[str, Any]` for a raw YAML mapping
  before a Pydantic model has parsed it, as in
  `api/content/sync/loader.py`.
- **A framework hook whose signature is not ours.**
  `__get_pydantic_core_schema__`, `model_post_init`, a SQLAlchemy
  upsert's values dict.

It is not an escape hatch for a type you have not worked out.

## References

| Task | Read |
|---|---|
| Declaring a `type` alias or a generic class or function | `references/aliases-and-generics.md` |
| Adding a model column, relationship or enum | `references/models-and-enums.md` |
| Declaring class-level types: `ClassVar` constants and the carrier to use | `references/class-variables.md` |

## Validation

- [ ] Every annotation is the most specific declared type that matches the use.
- [ ] Every known entity ID is annotated with its nominal type.
- [ ] No ID subclass gained a property.
- [ ] Parameters accept `Sequence` / `Iterable` / `Mapping` where the body only reads; returns are concrete.
- [ ] A collection return is empty rather than `None`.
- [ ] Every `Any` sits on unvalidated external data or a framework hook.
- [ ] An alias lives in the narrowest scope that uses it.
- [ ] Class configuration constants are `UPPER: ClassVar[...]`.
- [ ] A model column states its mapped attribute's type, and nothing in a model module knows about an ID class.
- [ ] A new internal value object is `@dataclass(frozen=True, slots=True)`.
