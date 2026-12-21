# Naming and visibility conventions

Proposed revision of [notes.md](notes.md). The numbered examples in
[playground.py](playground.py) illustrate the rules in one file. They do
not prescribe a package layout or rename SDK objects.

**For imports, follow the export lists. For members, ask who is allowed to
use them.** A leading underscore (LU) marks implementation details inside
a class. Python still lets callers reach those details.

## 1. Start at `scrydex.__all__`

A supported import must have a path through the public export lists.
Start at the root. Each exported package or module that serves as a public
namespace owns the next list. Stop at the first unlisted component.
Versioning guarantees cover each supported path.

This revises the root-only proposal. The [README](../../../README.md)
already teaches game and query imports. Both Pokémon and Lorcana define
`Rarity`. Flattening them would require aliases and a migration for callers.

| Edge case | Recommended ruling |
| --- | --- |
| `from scrydex import Scrydex` | Support it because the [root](../../../src/scrydex/__init__.py) lists `Scrydex`. |
| `from scrydex.pokemon import Rarity` | Support it because the root lists `pokemon` and [Pokémon](../../../src/scrydex/pokemon/__init__.py) lists `Rarity`. Keep Lorcana's type in its own namespace. |
| `PokemonClient` appears at both levels | Support both paths. Check that they resolve to the same class. |
| `from scrydex.pokemon.enums import Rarity` works | Treat the path as internal. The game does not export `enums`. Object identity alone cannot authorize a path. |
| An import binds `scrydex.errors` or exposes a helper via `import *` | Leave it unsupported unless explicitly listed. Python uses `__all__` for wildcard imports and still allows explicit imports of bound names. |
| A public name is lazy or only imported under `TYPE_CHECKING` | Require every listed name to resolve at runtime, including on a fresh import. A type-checking-only binding cannot satisfy that promise. |
| A proposed export has the same name as a submodule | Choose a distinct export name. Loading the submodule can replace its parent's binding. |
| An export moves or gains a new spelling | Preserve the old supported binding and list entry through deprecation. Treat removal as a compatibility change. |

### What crosses the boundary?

| Edge case | Recommended ruling |
| --- | --- |
| A caller receives `Iterator[Card]`, a nested `Price`, or an SDK enum in a callback | Export the SDK types callers need to name, including generic arguments, union alternatives and documented aliases. Leave standard and third-party types with their owners. |
| An iterator, resource or protocol has a hidden implementation | Publish the promised operations and any SDK protocol used to describe them. Keep the concrete implementation internal if callers never need to name it. For example, support `client.pokemon.get_card(...)` without promising a constructor for every intermediate object. |
| A method raises a documented SDK error | Export the catchable error and its supported SDK base. An incidental chained exception stays internal. Use the same spelling in imports and export lists, e.g. `ScrydexException`. |
| A class is exported so callers can annotate results | Document construction separately. Exporting a return type alone does not promise direct construction or subclassing. |

## 2. Organize by domain

Name modules and packages for their responsibilities. Prefer `parsing.py`
or `transport/` over a catch-all for private code. Existing directories
such as `core/` confer no visibility. No directory move follows from this rule.

Give each module an explicit `__all__` for names other modules may import.
Use `__all__ = ()` when there are none. A backend module's list helps
maintainers and cannot open a new public path by itself. A public namespace
should list only supported names. Import internal helpers from their owning
module instead of re-exporting them through that namespace.

## 3. Keep standalone names plain

Use no LU for packages, modules, classes, free functions, aliases, type
variables or module constants. A helper used once can stay beside an
exported model and out of the module's list. A nested function already
has local scope. A class nested inside another class is also a member, so
move an implementation-only nested class to module scope to avoid ambiguity.

## 4. Decide who uses a member

On a public object, treat ordinary unprefixed SDK members as supported.
On a backend object, the same spelling invites other maintainers to call
the member. Review inherited and generated members before exposing a type.

| Edge case | Recommended ruling |
| --- | --- |
| Public property with cached state | Expose `price` and store `_price`. A getter alone promises reads. Add a setter only when writes are supported. |
| Method, static method or class method used only by the owner | Use one LU. Subclasses should neither call nor override it. A decorator does not change the audience. |
| SDK subclasses must override a step | Use an LU and document the hook, when it runs and the return contract. Keep the calling method plain. Without an explicit hook contract, assume the LU member belongs to its owner. |
| Users are invited to implement a hook or protocol | Use a plain name and document the extension contract, including whether to call `super()`. Preserve names and compatible signatures on overrides. |
| A backend mixin contributes a plain method to a public class | Review it as public. Use an LU for an internal step or composition if the helper has an independent interface. |
| A dataclass needs internal state | Keep the field out of the generated constructor with `init=False` and out of the display with `repr=False` where appropriate. Decide equality separately. `asdict()` still includes it. Select output fields explicitly. |
| A public parameter is unused, or a wire key starts with `_` | Keep supported keyword names stable. Map external keys to plain public fields. A local discard `_` carries no API meaning. |

## 5. Share logic without widening a public class

If a sibling needs `_parse_price`, extract `parse_price` into the parsing
module and let both consumers call it. If the operation depends on shared
mutable state, give the state to a backend object with a plain method,
such as `RateLimiter.budget()`. If a supported method already does the
job, call it directly. Avoid reaching into another object's backing fields.

## 6. Preserve Python protocols

Avoid `__token` for privacy. Python mangles it inside a class, which
complicates overrides. Use `_token`. Keep required spellings such as
`__init__`, `__iter__`, `__all__` and `__init__.py`. Document supported
operations such as iteration even though their dunder methods are absent
from export lists. Treat metadata such as `__version__` as a separate
documented convention when promised. Its spelling alone gives no guarantee.

## 7. Test both sides

White-box tests may import backend code and inspect LU members. Keep user
examples and compatibility tests on supported paths. Never widen an
interface for a test.

- Check each export list for duplicates and missing bindings. Exercise
  documented aliases and check that backend names stay out of public lists.
- Test the operations a caller sees, including returned objects, keyword
  arguments, iteration, errors and supported overrides.
- Compare the proposed lists with the previous release. A test that walks
  only today's list cannot detect a deleted export.

For the SDK, start with [test_surface.py](../../../tests/unit/test_surface.py).
For the standalone examples, run `python playground.py` from this directory.

## 8. Apply the same audience rule to constants

| Edge case | Recommended ruling |
| --- | --- |
| Module default or sentinel | Use a plain name. Export it if callers are expected to import or pass it. Keep implementation sentinels out of public signatures where possible. |
| Class reads its own fixed limit | Use `_BURST_WINDOW`. A subclass needing its own calculation can own a separate LU constant. |
| Only SDK subclasses tune a limit | Use `_REQUESTS_PER_SECOND` and document the override point. This resolves the sketch's inconsistent treatment of hook methods and constants. |
| Users read or override a class constant | Use a plain name and document units and override behavior on the class. Class members need no separate root entry. |
| Unrelated classes share a limit | Move it to the owning module. Prefer an immutable value for shared collections so one caller cannot change another's defaults. |
| A public enum defines values | Use plain member names. Put helper constants outside the enum body because a single LU can still produce an enum member. |

## Quick review

1. Can a caller trace every supported import through the export lists?
2. Can they use the returned value, handle errors and supply inputs without
   importing an implementation module?
3. For each LU member, is the owner clear and is any allowed override explicit?
4. Do the examples, API docs and compatibility tests promise the same paths?

Autocomplete can still suggest internal names. Generate import documentation
from the public lists and describe members on their owning objects.
