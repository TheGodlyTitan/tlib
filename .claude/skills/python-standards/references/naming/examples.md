# Fix Patterns

Before/after for each kind of violation. Codes match `check_naming.py`.

## Contents

**Visibility (VIS)**
- LU on a class, function, module or module constant (VIS001, VIS003, VIS004, VIS005)
- Visibility-named folder (VIS002)
- Name mangling (VIS006)
- `__all__` problems (VIS007–VIS010)
- Leaked type in a public signature (VIS011, VIS012)
- Private member reached from another class (VIS013)
- Overriding a private method (VIS014)
- Overridden class constant with an LU (VIS015)

**Class attribute case (CAS)**
- UPPERCASE per-object attribute (CAS001)
- Lowercase shared value (CAS002)
- UPPERCASE attribute with no `ClassVar` (CAS003)
- `Final` attribute a subclass overrides (CAS004)
- Bare declaration a leaf subclass never sets (CAS005)
- Attribute shadowing its own type (CAS006)

**Both**
- Renaming safely

## LU on a class, function, module or module constant (VIS001, VIS003–VIS005)

Drop the underscore, keep it out of the top-level `__all__`, and list it in its module's `__all__`.

```python
# Before — mypkg/_pagination.py
_DEFAULT_PAGE = 100
class _Paginator: ...
def _chunk(ids, size): ...

# After — mypkg/pagination.py
__all__ = ("DEFAULT_PAGE", "Paginator", "chunk")
DEFAULT_PAGE = 100
class Paginator: ...
def chunk(ids, size): ...
```

If the module-level name is really one class's state, move it into the class as a `_NAME`
class constant or `_name` attribute instead.

## Visibility-named folder (VIS002)

Split by what the code does, not by who may use it.

```
Before                         After
mypkg/internal/              mypkg/transport/auth.py      build_headers
  helpers.py  (auth, parse)    mypkg/parsing.py             parse_card, parse_price
```

## Name mangling (VIS006)

```python
# Before
self.__token = token
def __refresh(self): ...

# After
self._token = token
def _refresh(self): ...
```

## `__all__` problems

**VIS007: no `__all__`.** Add one listing what the module offers to the rest of the package.

**VIS008: LU in `__all__`.** Exported names never take an LU. Rename the object, or remove it from `__all__`.

**VIS009: listed but not bound.** Usually a rename that was only half done.
```python
# Before
from mypkg.exceptions import ApiException
__all__ = ("ApiError",)

# After: pick one name and use it in both places
from mypkg.exceptions import ApiError
__all__ = ("ApiError",)
```

**VIS010: imported into `mypkg/__init__.py` but not exported.** Either add the name to `__all__`, or remove
the import. A half-exported name works for EUs, but it is not covered by the public contract.

## Leaked type in a public signature (VIS011, VIS012)

Anything an EU receives, passes in or catches must be exported.

```python
# models.py
@dataclass(frozen=True)
class Card:
    price: Price          # EUs receive Price → export it

# mypkg/__init__.py
from mypkg.models import Card, Price
__all__ = (..., "Card", "Price")
```

For an exception that isn't exported, either export it or raise an exported one instead (often a subclass of `ApiError`).

## Private member reached from another class (VIS013)

Extract the logic. Don't promote the member to public.

```python
# Before — sets.py
class SetsAPI:
    def cheapest(self, raw_cards):
        return min(CardsAPI()._parse_price(r) for r in raw_cards)

# After — parsing.py
def parse_price(raw: dict) -> Price: ...

# cards.py and sets.py both call parsing.parse_price()
```

The same applies to class constants. If an unrelated class reads `RateLimiter._BURST_WINDOW`, make it a
module constant `BURST_WINDOW` in `transport/ratelimit.py`.

## Overriding a private method (VIS014)

Decide whether the base meant the method to be a hook.

```python
# Option A: it is a hook. Document it in the base.
class RateLimiter:
    def _adjust_budget(self) -> None:
        """Override to adjust the budget before each request."""

# Option B: it isn't a hook. The subclass overrides a public method instead,
# or the base grows a real hook.
class BulkRateLimiter(RateLimiter):
    def budget(self) -> float:
        return super().budget() * self._WINDOW_ADJUSTMENT
```

## Overridden class constant with an LU (VIS015)

```python
# Before
class RateLimiter:     _BURST_WINDOW = 1.0
class TurboLimiter(RateLimiter): _BURST_WINDOW = 0.5

# After — rename in both classes and at every read
class RateLimiter:     BURST_WINDOW = 1.0
class TurboLimiter(RateLimiter): BURST_WINDOW = 0.5
```

## UPPERCASE per-object attribute (CAS001)

If it is assigned per object, it is per-object state.

```python
# Before
class Client:
    def __init__(self, api_key: str) -> None:
        self.TIMEOUT = 30.0            # every client can be given a different one

# After — one of these, depending on what you meant
class Client:
    def __init__(self, timeout: float = 30.0) -> None:
        self.timeout = timeout         # per object → lowercase

class Client:
    TIMEOUT: ClassVar[float] = 30.0    # shared → UPPERCASE, out of __init__
```

## Lowercase shared value (CAS002)

```python
# Before — core/resource.py
class BaseResource:
    path: ClassVar[str]
    column: ClassVar[str] = "data"

# After — rename the attribute and every read of it
class BaseResource:
    PATH: ClassVar[str]
    COLUMN: ClassVar[str] = "data"
```

Rename every subclass override and every `self.path` / `cls.path` read with it — a missed one keeps
working until the subclass that still sets `path` is the one being used. If the uppercased name
would collide with its own type (`TCG: ClassVar[TCG]`), pick a name for the role: `GAME: ClassVar[TCG]`.

If the value really does differ per object, the annotation was the mistake: drop `ClassVar` and keep
the name lowercase.

## UPPERCASE attribute with no `ClassVar` (CAS003)

```python
# Before — utils/logging.py
class ColorFormatter(logging.Formatter):
    LEVEL_COLORS = {logging.ERROR: RED}

# After
class ColorFormatter(logging.Formatter):
    LEVEL_COLORS: ClassVar[dict[int, str]] = {logging.ERROR: RED}
```

On a Pydantic model or a dataclass this is not cosmetic: without `ClassVar` the name becomes a field.

```python
# Before — a serialized field named SCHEMA, with a mutable default
class Event(ScrydexModel):
    SCHEMA = {"type": "object"}

# After — a shared value
class Event(ScrydexModel):
    SCHEMA: ClassVar[dict[str, Any]] = {"type": "object"}
```

## `Final` attribute a subclass overrides (CAS004)

```python
# Before
class Paginator:
    MAX_PAGE_SIZE: Final = 100
class BulkPaginator(Paginator):
    MAX_PAGE_SIZE = 500          # Final forbids this

# After — the base decides which it is
class Paginator:
    MAX_PAGE_SIZE: ClassVar[int] = 100
```

## Bare declaration a leaf subclass never sets (CAS005)

```python
# Before — BaseResource declares `ENTITY: ClassVar[str]`; this subclass never sets it
class PokemonListingsResource(BaseResource):
    PATH = "listings"

# After — one of these
class PokemonListingsResource(BaseResource):
    PATH = "listings"
    ENTITY = "listing"                     # supply the value
```

Or, if this subclass genuinely has no such value, the base declaration was wrong: give it a default
(`ENTITY: ClassVar[str] = ""`) or move the requirement down to the subclasses that do need it.

## Attribute shadowing its own type (CAS006)

```python
# Before — inside the class body, `TCG` now means the attribute
class Namespace:
    TCG: ClassVar[TCG]

# After — name the role, not the type
class Namespace:
    GAME: ClassVar[TCG]
```

## Renaming safely

1. Run `surface.py PKG --lookup NAME --tests tests/` to list every usage.
2. Rename the definition and every usage, including tests, docs and `__all__` lists.
3. Re-run `check_naming.py` and the test suite.
4. If the old name was in the top-level `__all__`, it was public. Removing or renaming it is a breaking
   change that needs a deprecation path. Don't rename public names silently.

A case change (`path` → `PATH`) is a rename like any other, and on a class attribute it reaches
further than the definition: every subclass override, every `self.`/`cls.` read, and any
`getattr(obj, "path")` built from a string. Grep the bare string too.