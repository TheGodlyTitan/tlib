# Aliases and Generics

Answers: Which form does an alias take, where does it live, and how is a
generic parameter declared?

## Aliases

**`type X = ...` always.** Never `TypeAlias`. Every alias uses the
statement form.

**Generic aliases take their parameter in brackets:**

```python
type ServiceGenerator[T] = AsyncGenerator[T, None]
type RangeMap[K]         = dict[K, Range]
type AdminCallback[T]    = Callable[[Interaction, T], Awaitable[None]]
```

A docstring on an alias is owned elsewhere, not here.

## Placement

A type lives with the code that uses it. Put an alias in the narrowest
scope that covers all of its consumers, and never in a broader
`types.py` than that.

| Used by | Lives in |
|---|---|
| One module | That module; prefix with an underscore if private. |
| Several modules of one package | That package's `types.py`. |
| Several packages | The `types.py` of their nearest common parent. |

A package's `types.py` holds that package's types and nothing from
outside it:

- `database/types.py` holds database types, such as the `*Relation`
  aliases. It does not hold bot types.
- `bot/types.py` holds types shared across the bot. It does not hold
  database types.
- `bot/ui/types.py` holds types shared across the bot's UI. A type used
  by one UI module stays in that module, and a type the rest of the bot
  also uses moves up to `bot/types.py`.
- `bot/cogs/<name>/types/` holds that extension's types.

Start local and move an alias up only when a second consumer appears.
Moving up means moving it to the next scope in the table, not straight
to the widest one. Export a shared alias in `__all__`.

## Declaration

Declare aliases at module level, below the imports and above the first
class or function. Group related ones under a section comment and
column-align the `=`:

```python
type PrintRelation     = Literal["card"]
type CardRelation      = Literal["prints", "pokedex", "set", "copies"]
type SetRelation       = Literal["rarities", "cards"]
type ExpansionRelation = Literal["sets", "series"]
```

## Alias Bodies

An alias body is lazy, so never quote inside it. A `type` statement does
not evaluate its right-hand side until something reads `__value__`.
Names that exist only under `TYPE_CHECKING` therefore work unquoted, so
reference them bare.

```python
# Correct
type PoolMap = Mapping[str, PrintPool]

# Avoid: the quotes do nothing
type OnVerified = Callable[["Interaction"], "Awaitable[None]"]
```

Drop leftover quotes when you are next in the file; do not sweep.

## Generics

Use PEP 695 brackets. Put the parameter on the class or function, not in
a module-level `TypeVar`.

```python
class Repository[Model]:
class SoftDeleteRepository[Model: SoftDeleteMixin, Key](...):
def coerce_enum[E: Enum](enum_cls: type[E], value: str | E) -> E:
def _parse[M: ContentEntity](...)
```

A bound goes after a colon inside the brackets. Convert a leftover
module-level `TypeVar` when you are already editing it.