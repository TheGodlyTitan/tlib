# Class Types

The codebase uses sections that are not part of NumPy style. Use only
the ones below, as shown. Don't invent new sections; if an object needs
one, flag it instead.

Each takes the slot `Attributes` would hold in the section order.
Include it only when the object has something to list.

## Enums

**Applies to:** `enum.Enum` and its subclasses (`StrEnum`, `IntEnum`, `IntFlag`).

**Rule:** Add a `Members` section listing each member with a short description, aligned.

**Example:**

```
Members
-------
`REGULAR` 
  Standard expansions.
`SPECIAL`
  Special or limited release expansions.
`ENERGY` 
  Energy only release expansions.
```

## Discord Cogs

**Applies to:** `discord.ext.commands.Cog` and its subclasses (`GroupCog`).

**Rule:** Add a `Commands` section listing each slash command as the user types
it: group name, command `name=`, then each parameter under its `rename` value if 
it has one, otherwise its Python name. Write required parameters (no default) as 
`[required]` and optional ones as `<optional>`. Omit descriptions; `description=` covers them.

**Example:**

```
Commands
--------
`/catalog menu`
`/catalog series [category] <era>`
`/catalog expansions [series]`
```

## Discord UI Views

**Applies to:** `discord.ui.View` and `discord.ui.LayoutView`.

**Rule:** Add a `Components` section listing each component the view
adds, by class name. Skip layout wrappers (containers, action rows)
and components inherited from a base view. Omit descriptions unless a
name doesn't say what the component does.

**Example:**

```
Components
----------
`CardSelect`
`BackButton`
`OptionsButton`
```

## SQLAlchemy Models

**Applies to:** `sqlalchemy.orm.DeclarativeBase` and its subclasses
(the project's `icollect.database.models.Base`).

**Rule:** In the extended description, say what one row represents,
including a composite or natural primary key. Then add whichever of
these sections has something to say, in this order:

- `Relationships`: what each relationship links, plus any cascade or
  loading behavior the `relationship()` call doesn't make obvious.
- `Constraints`: each unique or check constraint, in domain terms.

Skip any line that only restates the source.

**Example:**

```
Relationships
-------------
`copies`
  Every Copy owned by this player; deleted with the player
`pity` 
  The player's one Pity row, loaded eagerly

Constraints
-----------
`(player_id, print_id)`
  Unique; a player holds at most one row per print
`quantity >= 0`
  A row is deleted at zero, never stored
```