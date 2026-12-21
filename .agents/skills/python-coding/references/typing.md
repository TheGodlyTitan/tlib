# Typing

Annotations exist so a static checker catches a wrong type or a missing
`None` before a caller does. Every rule here serves that.

**Owns:** what an annotation says. Which type is correct for a value, how
precise it has to be, and which form the type is written in. The
declaration and placement of a `type` alias, and how a generic parameter
is declared.

**Does not own:** which annotation-only names go inside `TYPE_CHECKING`
(`references/imports.md`), how a type is written inside a docstring or the docstring
on an alias (`references/docs.md`), whether a class attribute is `ClassVar` and what
case it takes (`references/naming.md`), or the column alignment of an alias group
(`references/layout.md`).

## Precision

Annotate the most specific declared type that matches the use. A general
type where a specific one exists throws away what a checker could have
caught, and tells the next reader less than the code already knows.

- **An enum member is its own enum, never `Enum` or its storage type.** A
  rarity is `CardRarity`, not `str`.
- **A parsed value is the type it parsed into.** Once a model has
  validated an external payload, the types inside it are known; annotate
  them.

Precision is not a licence to invent a type. If no declared type matches
the value, the general one is correct.

**Nominal ID classes are not used in this project.** An entity ID is the
type it actually is -- usually `str`. Do not introduce a `str` subclass
or a `NewType` per entity without a ruling: it is a design decision about
the whole surface, not a local annotation choice.

## Signatures

### Nullability and unions

- **`X | None`, never `Optional[X]`.**
- **`X | Y`, never `Union[X, Y]`.**

### Builtin generics

Use `list[Card]`, `dict[str, int]`, `tuple[CardID, PrintID]` and
`frozenset[str]`. Never import `List`, `Dict`, `Tuple` or `Set`.

### Return types

Every function gets one, including `-> None`. Private helpers and
decorator factories are not an exemption; annotate a new one regardless
of whether it is private.

### Parameters and returns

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

### Empty collections

A collection return is `[]` or `{}` when empty, never `None`. A single
lookup returns `Model | None`.

## Any

`Any` is allowed only where the data genuinely has no type yet:

- **Unvalidated external data.** `dict[str, Any]` for a decoded response
  body before a model has parsed it.
- **A framework hook whose signature is not ours.**
  `__get_pydantic_core_schema__`, `model_post_init`, a serializer's
  values dict.

It is not an escape hatch for a type you have not worked out.

## Aliases

**`type X = ...` always.** Never `TypeAlias`, and never a bare
assignment. Generic aliases take their parameter in brackets:

```python
type ServiceGenerator[T] = AsyncGenerator[T, None]
type RangeMap[K]         = dict[K, Range]
type ListOrEmpty[T]      = Annotated[list[T], BeforeValidator(none_to_empty)]
```

### Placement

A type lives with the code that uses it. Put an alias in the narrowest
scope that covers all of its consumers, and never in a broader
`types.py` than that.

| Used by | Lives in |
|---|---|
| One module | That module. |
| Several modules of one package | That package's `types.py` or `aliases.py`. |
| Several packages | The same file in their nearest common parent. |

A package's alias module holds that package's types and nothing from
outside it. Start local and move an alias up only when a second consumer
appears, and then to the next scope in the table rather than straight to
the widest one. Export a shared alias in that module's `__all__`.

### Declaration

Declare aliases at module level, below the imports and above the first
class or function. Group related ones and column-align the `=`
(`references/layout.md` owns the column):

```python
type PrintRelation     = Literal["card"]
type CardRelation      = Literal["prints", "pokedex", "set", "copies"]
type SetRelation       = Literal["rarities", "cards"]
type ExpansionRelation = Literal["sets", "series"]
```

A closed set of accepted strings is a `Literal` alias, not `str`.

### Alias bodies

An alias body is lazy, so never quote inside it. A `type` statement does
not evaluate its right-hand side until something reads `__value__`, so
names that exist only under `TYPE_CHECKING` work unquoted.

```python
# Correct
type PoolMap = Mapping[str, PrintPool]

# Avoid: the quotes do nothing
type OnVerified = Callable[["Interaction"], "Awaitable[None]"]
```

Drop leftover quotes when you are next in the file; do not sweep.

## Generics

Use PEP 695 brackets. Put the parameter on the class or function, never
in a module-level `TypeVar`.

```python
class BaseResource[ModelT: BaseModel]:
class CardsResource[CardT: CardEntity](ExpansionScopedResource[CardT]):
def coerce_enum[E: Enum](enum_cls: type[E], value: str | E) -> E:
```

A bound goes after a colon inside the brackets. Convert a leftover
module-level `TypeVar` when you are already editing it.

## Carriers

Which base a new type-carrying class takes.

| For | Use |
|---|---|
| Anything parsed from outside the process | `BaseModel` |
| An internal value object | `@dataclass(frozen=True, slots=True)` |
| A closed set of named values | `StrEnum` |

- **Pydantic models are not frozen by default**, so do not assume
  immutability. Validation goes in `field_validator` and
  `model_validator` rather than in the caller.
- **Reach for both `frozen=True` and `slots=True`** unless you have a
  reason not to. An internal value object is read-only once built.
- **`StrEnum` is the default enum base.** Use `IntFlag` for a bit set
  that combines, `IntEnum` where the ordering is the point, and
  `(float, Enum)` only for a float-valued enum.
- **A class object is `type[X]`**, not the bare class.
- **A fixed sequence of names is `tuple[str, ...]`**, not `list[str]`.

## Scripts

```bash
python scripts/check_typing.py src tests
python scripts/check_typing.py --strict src/scrydex
python -I scripts/test_check_typing.py
```

`scripts/check_typing.py` checks the half of this reference that lives in
the syntax tree: union and generic spelling, missing return annotations,
alias form, quoted names in an alias body, and a module-level `TypeVar`.
With no paths it checks `src`, `tests` and `examples`. Exit 0 means clean
or warnings only, 1 means an error (or any finding with `--strict`), and 2
means a path does not exist or a file does not parse.

`no-return` is the only **warning**; it is the one rule whose backlog is
large enough that a blind sweep would breach the no-sweep rule in
`SKILL.md`. Everything else is an error. Suppress one rule on one line
with `# typing: ignore[rule]`, and give the reason.

What no script can see: whether a type is the *most specific* one that
matches, whether a parameter should have been widened, whether an `Any`
is justified, and whether an alias sits in the narrowest scope. Those are
the checklist below.

## Validation

Judgment items first; `check_typing.py` covers the rest.

- [ ] Every annotation is the most specific declared type that matches
      the use.
- [ ] Parameters accept `Sequence` / `Iterable` / `Mapping` where the
      body only reads; returns are concrete.
- [ ] A collection return is empty rather than `None`.
- [ ] Every `Any` sits on unvalidated external data or a framework hook.
- [ ] Every alias is in the narrowest scope that covers its consumers.
- [ ] A new internal value object is
      `@dataclass(frozen=True, slots=True)`.

Checked by the script, and listed here only so a shell-less session knows
to walk them by hand: `X | None` and `X | Y` rather than `Optional` or
`Union`; builtin generics rather than `List`, `Dict`, `Tuple` or `Set`; a
return type on every function, `-> None` included; every alias a `type`
statement with nothing quoted in its body; generic parameters in PEP 695
brackets rather than a module-level `TypeVar`.
