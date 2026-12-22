# Class Variables

Answers: How is a class-level configuration constant declared, and which
carrier does a new class use?

## ClassVar Constants

A constant a subclass sets to configure inherited behaviour is
`UPPER_CASE`, annotated `ClassVar[...]`, and assigned on the subclass.

```python
MODEL:         ClassVar[type[Card]] = Card
ENTITY:        ClassVar[str] = "card"
RESTRICTED_BY: ClassVar[str] = "prints"
ORDER_BY:      ClassVar[tuple[str, ...]] = ("id",)
SEARCH_FIELDS: ClassVar[tuple[str, ...]] = ("name",)
RELATIONS:     ClassVar[RelationMap] = {...}
```

- **A class object is `type[X]`**, not the bare class.
- **A fixed sequence of names is `tuple[str, ...]`**, not `list[str]`. It
  is class-level configuration and nothing mutates it.
- **A closed set of accepted strings is a `Literal` alias**, not `str`.
  The `*Relation` aliases in `database/types.py` each name exactly the
  values one repository's `load=` accepts.

## Carriers

### Pydantic

`BaseModel` for anything parsed from outside the process: config YAML,
content YAML. These are not frozen by default, so do not assume
immutability. Validation goes in
`field_validator` and `model_validator` rather than in the caller.

### Dataclasses

`@dataclass(frozen=True, slots=True)` for an internal value object.
Reach for both unless you have a reason: a pool, a draw result and a
walk result are all read-only once built.