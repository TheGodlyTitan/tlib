# Lib

The shared vocabulary, and nothing else. Enums, ID types, the short-code
encoding, and the enum-keyed aliases built on them: the names and identities
every stratum speaks in.

```python
from icollect.lib.enums import CardRarity, Currency
from icollect.lib.types import CardID, PlayerID
from icollect.lib.short_code import ShortCode
```

## Everything imports it, and it imports nothing back

`lib/` reaches for the standard library and Pydantic, and for no other package
in this project. That is the only rule this package has, and it is the one
property a single test can hold:

```bash
grep -rn "from icollect\.\|import icollect\." icollect/lib   # nothing outside icollect.lib
```

Adding a project import here would create the first cycle in the codebase, so
anything that needs one belongs somewhere else.

## Four jobs left, in phase 5

This package held five unrelated jobs behind one vague name, and only the
vocabulary earned the position. What went, and where:

| Was | Is | Why |
|---|---|---|
| `lib/logging/` | `icollect/utils/logging/` | A process service with one caller, `__main__`. Not a name anything shares. |
| `lib/pydantic/` | `icollect/utils/pydantic/` | A utility the config models are written with. Its consumers are ten component `config.py` modules, not this floor. |
| `lib/errors.py` roots | `icollect/errors.py` | `iCollectException` and `ICollectError`, which five packages' error modules subclass. |
| `lib/errors.py` config | `icollect/errors.py` | `ConfigError` and `MissingEnvironmentVariable`, beside the base they subclass. |
| `lib/errors.py` icons | `bot/errors.py` | `IconError` is a Discord emoji concept, and both its consumers are the client. |
| `lib/levels.py` | `api/leveling/curve.py` | The XP curve. It stayed while `PlayerLevel.level` read it from below; that property is gone, so it went up to the stratum that owns it. |
| `lib/types/types.py` `ServiceGenerator` | `runtime.py` | The transaction's own return type. |

What stays is `enums/`, `types/ids.py`, `short_code.py` and the enum-keyed
aliases in `types/types.py`. The IDs and the short code stay below Data rather
than beside the service layer because 31 Data files import the ID classes and
a database model imports `ShortCode`: promoting either would make `database/`
and `pools/` import a stratum above them.

## Enum members are database values, so they cannot be renamed

Every domain enum is a `StrEnum` over `auto()`, which means the member's own
lowercased name is its value, and that value is what `StringEnum` writes to the
column:

```python
CardRarity.TCG_RARE_HOLO     # "tcg_rare_holo", in the database and in YAML
```

Renaming a member silently changes the stored representation and orphans every
existing row and every hand-authored `data/content/**.yml` that names the old
slug. Adding members is free; renaming one is a migration plus a content edit.

`PrintFlags` is the sharper case, because it is an `IntFlag` and `FlagEnum`
stores the raw bit value as a `BigInteger`. The bit positions are the data.
Reordering members, or reusing a gap, rewrites what existing prints mean without
touching a single row.

Its numbering is deliberately sparse: bits 3 and 4 are unused, and most of the
flags above bit 5 gate features that do not exist yet (Wonder Swap, the
marketplace, the auction house, grading, showcases, wishlists, pull alerts).
They are stored and read, and nothing enforces them yet.

## IDs are distinct types that carry no structure

`SeriesID`, `ExpansionID`, `SetID`, `CardID` and `PrintID` are `str` subclasses
rather than `type X = str` aliases, so passing a `SetID` where a `CardID` is
expected is a type error instead of silently accepted. At runtime they are
plain strings.

They are opaque on purpose. A retired ID hierarchy in this codebase parsed
structure back out of the string, deriving a card's expansion from its own
prefix and a series' category from its own. Every live call site reads the field
off the row or the cached object instead, so no subclass here adds anything but
a name.

`CopyID` is a `uuid.UUID`. `PlayerID` is `str | int`, matching how discord.py
types a snowflake.



## Short codes are generated then checked, not reserved

`ShortCode.generate` makes a random five-character code and
`ShortCode.generate_unique` retries against a caller-supplied set of taken ones,
raising `CodeSpaceExhausted` when the space is full. There is no reservation
step, so uniqueness holds only within the scope the caller passes.
`CopyRepository` passes one player's existing tags, which is what makes a copy
tag unique per player rather than globally.


## Gaps

Two symbols carry a `@deprecated` marker and still work:
`CardSupertype.from_str` (use `parse`) and `SeriesCategory.is_tcg` (use
`is_official`). A third, `validate_no_duplicates`, left with
`icollect/utils/pydantic/`.

`lib/types/types.py` says in its own docstring that it is a holding pen for
types not yet worth their own module, and with `ServiceGenerator` gone it
holds three enum-keyed aliases that belong together.

There is no `lib/__init__.py`, so `icollect.lib` is a namespace package. It
works and nothing depends on it being one.

Nothing under `lib/` has tests. The piece most worth pinning is `Range.roll`
across its three input forms. `calculate_level` left with the XP curve and is
covered by `tests/api/leveling/`.
