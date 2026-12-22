# Visibility: Full Standard

How this project marks code as public or internal, and when to use a leading underscore (LU).
This covers **visibility**: whether a name takes an underscore and where it lives. The case of a
class attribute is a separate decision, in `references/naming/attributes.md`.

Checked by `scripts/check_naming.py` as `VIS001`–`VIS015`.

## Contents
- Terms
- Rule 1: The public surface is the top-level `__all__`
- Rule 2: Directories organize by domain, not by visibility
- Rule 3: Classes never take an LU
- Rule 4: LU is reserved for class internals
- Rule 5: Shared private logic gets extracted, not promoted
- Rule 6: No double-underscore name mangling
- Rule 7: Tests may access anything
- Rule 8: Constants
- Tradeoff

## Terms

| Term | Meaning |
|---|---|
| **EU** | End user: someone who installs the package and calls it |
| **Maintainer** | Someone working on the package's source |
| **Public surface** | Everything exported from the top-level `__init__.py` via `__all__`. Covered by versioning guarantees |
| **Backend** | Code that supports the public surface but isn't part of it. Usable by maintainers, unsupported for EUs |
| **LU** | Leading underscore (`_name`) |

## Rule 1: The public surface is the top-level `__all__`

`mypkg/__init__.py` re-exports every EU-facing name and lists it in `__all__`. If a name isn't
there, it isn't public, however it's spelled.

```python
# mypkg/__init__.py
from mypkg.client import DEFAULT_TIMEOUT, Client
from mypkg.models import Card, Price
from mypkg.exceptions import ApiError, NotFoundError

__all__ = (
    "NotFoundError",
    "DEFAULT_TIMEOUT",
    "ApiError",
    "Client",
    "Price",
    "Card",
)
```

Every name in `__all__` must actually be bound in `__init__.py`. A mismatch such as importing
`ApiException` while listing `ApiError` breaks `from mypkg import *` and the generated docs.

Anything an EU **receives, catches, or passes in** (models, exceptions, enums, type aliases used in
public signatures) must be in `__all__`, even if the EU never builds it directly.

```
from mypkg import Client                  → supported
from mypkg.client import Client           → works, but use the top-level import
from mypkg.transport.auth import build_headers   → works, no guarantees
```

## Rule 2: Directories organize by domain, not by visibility

Packages and modules are named for what they do (`transport/`, `pagination.py`, `parsing.py`), never
for who may use them. There is no `internal/`, `backend/` or `core/` catch-all: a folder like that
says nothing about its contents and slowly fills with unrelated code. Folders are organizational
structures, not general containers.

Public and backend code sit side by side in the same tree. The only thing separating them is Rule 1.
A module can hold both kinds: `models.py` can contain an exported `Card` next to a helper that is
never re-exported.

```python
# mypkg/transport/auth.py — no underscores needed
__all__ = ("build_headers",)

def build_headers(api_key: str, team_id: str) -> dict[str, str]: ...
```

Every module defines `__all__` to list what it exports *to the rest of the package*.

## Rule 3: Classes never take an LU

A class is an interface for its methods. Whether it's public or backend is decided by Rule 1, not by its name.

```python
class Paginator: ...      # ✓ in mypkg/pagination.py, not exported
class _Paginator: ...     # ✗
```

## Rule 4: LU is reserved for class internals

Inside a class, a single LU marks only:

- **Class-private methods**: called only by that class's own methods.
- **Backing attributes**: state behind a property, or otherwise managed by the class.
- **Subclass hooks**: methods meant to be overridden by subclasses, never called by EUs. Say so
  in the docstring ("Override to ..."). That is what separates a hook from a class-private method.

EU-facing methods and attributes never take an LU.

```python
class Client:
    def __init__(self, api_key: str, team_id: str) -> None:
        self._api_key = api_key                 # backing attribute
        self._headers: dict | None = None       # backing attribute

    @property
    def headers(self) -> dict[str, str]:        # EU-facing
        if self._headers is None:
            self._headers = self._build_auth()
        return self._headers

    def get_card(self, card_id: str) -> Card:   # EU-facing
        raw = self._on_response(send_request(f"/cards/{card_id}", self.headers))
        return parse_card(raw)

    def _build_auth(self) -> dict[str, str]:    # class-private
        return build_headers(self._api_key, self._team_id)

    def _on_response(self, raw: dict) -> dict:  # subclass hook
        """Override to inspect raw responses. EUs never call it."""
        return raw
```

**Overriding.** A subclass may override public methods (`budget()`) and documented hooks. It must
not override a *class-private* method. If a subclass needs to, the base should turn that method into a hook by documenting it as one.

## Rule 5: Shared private logic gets extracted, not promoted

If a class-private method turns out to be needed by another class, **don't** drop the LU and make it
a public method. That would add it to the class's interface just because a sibling needed it. Move the logic
into a backend function in the module for its domain, and have both classes call that.

```
Before:  CardsAPI._parse_price()   ← SetsAPI now needs it too
After:   parsing.parse_price()     ← both call this
```

Subclasses reaching an inherited `_member` via `self` are not "another class". `other._x` inside the
same class (e.g. `__eq__`) is fine.

## Rule 6: No double-underscore name mangling

`__name` triggers name mangling, which exists to avoid name clashes in subclasses, not to hide things.
It silently renames the attribute (`self.__token` is stored as `_ClassName__token`), which makes
debugging and testing harder. A single LU is enough. Dunder methods (`__init__`, `__repr__`) are
unaffected.

## Rule 7: Tests may access anything

Tests can import backend modules and call LU members directly. Never make something public just so
it can be tested.

## Rule 8: Constants

**Module constants** never take an LU. EU visibility is controlled by `__all__`. Decide on purpose whether
each one is exported, because constants are the easiest names for EUs to depend on by accident.

```python
DEFAULT_TIMEOUT = 30.0                        # mypkg/client.py — exported
BASE_URL = "https://api.example.com"          # mypkg/transport/http.py — backend
RETRY_STATUSES = frozenset({429, 502, 503})   # backend
```

**Class constants:**

| Used how | LU? |
|---|---|
| Read only by its own class | `_NAME` |
| Overridden by subclasses | No LU |
| Read or passed in by EUs | No LU |
| Needed by an unrelated class | Extract to a module constant (Rule 5) |

```python
class RateLimiter:
    REQUESTS_PER_SECOND: ClassVar[int] = 10   # subclasses override it → no LU
    _BURST_WINDOW: ClassVar[float] = 1.0      # only RateLimiter reads it → LU

class BulkRateLimiter(RateLimiter):
    REQUESTS_PER_SECOND = 50                  # the override
    _WINDOW_ADJUSTMENT: ClassVar[int] = 10    # subclass-only, read only by this class → LU
```

The `UPPERCASE` spelling and the `ClassVar` annotation above come from the case standard
(`references/naming/attributes.md`), not from this one. Decide the underscore here, the case there.

Note the asymmetry with methods. An overridden *method* is a hook and keeps its LU. An overridden
*constant* drops it.

## Tradeoff

Nothing in a backend name or path signals that it's backend. IDEs and type checkers won't warn an EU
who imports `mypkg.transport.auth.build_headers`, and autocomplete still suggests it. The contract
relies on Rule 1 and documentation:

- The README states that only top-level package imports are supported.
- Generated API docs include only names in the top-level `__all__`.
- Any import from deeper than the top-level package is unsupported, even when it points at a public
  module like `mypkg.client`.