# Models and Enums

Answers: What does a model column annotation state? Which enum base
belongs where, and how does an enum column reach the database?

## The Model Layer Is Pure

A model holds data and validates it atomically. It knows nothing about
the rest of the program.

**A column annotation states the type of the mapped attribute**, which
is the value SQLAlchemy hands back on a loaded instance. For a plain
column that is the stored type, so nothing richer is annotated and
nothing is inferred:

```python
id:      Mapped[str]
set_id:  Mapped[str]
copy_id: Mapped[uuid.UUID]
```

- **An entity ID column is its own stored type, not the ID class.** The
  `Mapped[str]` is accurate: a `String` column returns a plain `str`, so
  `Mapped[CardID]` would claim something the mapper does not deliver.
  The nominal ID types start at the repository boundary, where a wrong
  ID does damage.
- **Never register the ID classes in the declarative base.** No
  `type_annotation_map`. It hands the model layer knowledge of the
  program that the model layer has no business holding.
- **Never widen an annotation to dodge a resolution problem.** If a type
  will not resolve when mappers configure, fix the import or pass the
  type to `mapped_column`.

## Nullability

A nullable column is `Mapped[X | None]`.

## Relationships

Annotate what you get back: `Mapped[ExpansionSet]` for a scalar,
`Mapped[list[PokedexNumber]]` for a collection.

## Enums

`StrEnum` is the default. Use `IntFlag` for a bit set that combines,
`IntEnum` where the ordering is the point, and `(float, Enum)` only for
a float-valued enum.

## Enum Columns

An enum column is the one place a column annotation is not the stored
type, because it is still the mapped attribute's type. A `TypeDecorator`
converts on the way in and out, so the attribute really is an enum
member and the string or integer exists only in storage:

```python
rarity:   Mapped[CardRarity]   = mapped_column(StringEnum(CardRarity), ...)
subtypes: Mapped[CardSubtypes] = mapped_column(FlagEnum(CardSubtypes), ...)
```

Annotating the storage type here would be the inaccurate choice:
`Mapped[int]` on an `IntFlag` column describes a value that never
reaches a caller.

Pick the decorator matching the enum's base: `StringEnum`,
`IntegerEnum`, `FlagEnum` or `FloatEnum`.

**Import the enum at runtime in a model module.** SQLAlchemy resolves
`Mapped[...]` when mappers configure, so a name imported only for
annotations fails there.
