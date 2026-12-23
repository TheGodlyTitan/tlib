# Naming Visibility Conventions

How scrydex.py marks code as public or internal, and when to use a leading underscore (LU).

This covers **visibility**, not naming style. It doesn't say what to call a thing, only whether its name gets an underscore and where it lives.

---

## Core Principle

The public API is defined by **import path**, not by underscores.

> Only names importable directly from `scrydex` are public. Everything else is internal and can change without notice.

Underscores are kept for one narrow case: internals *of a single class*. Packages, modules, classes, and functions never take a leading underscore.

---

## Terms

| Term | Meaning |
|---|---|
| **EU** | End user. Someone who installs the SDK and calls it. |
| **Maintainer** | Someone working on the SDK's source. |
| **Public surface** | Everything exported from `scrydex/__init__.py` via `__all__`. Covered by versioning guarantees. |
| **Backend** | Code that supports the public surface but isn't part of it. Usable by maintainers, unsupported for EUs. |
| **LU** | Leading underscore (`_name`). |

---

## Rules

### 1. The public surface is `scrydex.__all__`

`scrydex/__init__.py` re-exports every EU-facing name and lists it in `__all__`. If a name isn't there, it isn't public, no matter how it's spelled.

```python
# scrydex/__init__.py
from scrydex.client import ScrydexClient
from scrydex.models import Card, Set, Price
from scrydex.errors import ScrydexException, RateLimitError, NotFoundError

__all__ = [
    "ScrydexClient",
    "Card",
    "Set",
    "Price",
    "ScrydexError",
    "RateLimitError",
    "NotFoundError",
]
```

Anything an EU receives, catches, or passes in (models, exceptions, enums, type aliases used in public signatures) must be in `__all__`, even if the EU never builds it directly.

### 2. Directories organize by domain, not by visibility

Packages and modules are named for what they do (`transport/`, `pagination.py`, `parsing.py`), never for who may use them. There is no `internal/`, `backend/`, or `core/` catch-all. A folder like that says nothing about its contents and slowly fills with unrelated code.

Public and backend code sit side by side in the same domain-organized tree. The only thing that separates them is Rule 1: whether a name is re-exported from `scrydex/__init__.py`.

```
scrydex/
├── __init__.py          # public surface + __all__
├── client.py            # ScrydexClient          (exported)
├── models.py            # Card, Price            (exported)
├── exceptions.py        # ScrydexError, ...      (exported)
├── transport/
│   ├── __init__.py
│   ├── auth.py          # build_headers()        (not exported)
│   └── http.py          # send_request()         (not exported)
├── parsing.py           # parse_card(), parse_price()   (not exported)
└── pagination.py        # Paginator              (not exported)
```

```python
# scrydex/transport/auth.py — no underscores needed
def build_headers(api_key: str, team_id: str) -> dict[str, str]:
    ...
```

Every module should still define `__all__` to list what it exports to the rest of the package. A module can also hold both kinds of name. For example, `models.py` could contain an exported `Card` alongside a helper that is never re-exported.

### 3. Classes never take an LU

A class is an interface for its methods. Whether it's public or backend is decided by whether it's exported in `scrydex.__all__` (Rule 1), not by its name.

```python
# Good
class Paginator: ...          # in scrydex/pagination.py, not exported

# Avoid
class _Paginator: ...
```

### 4. LU is reserved for class internals

Inside a class, use a single LU only for:

- **Class-private methods**, called only by that class's own methods.
- **Backing attributes**: state that sits behind a property or is managed by the class.
- **Subclass hooks**: methods meant to be overridden by subclasses, not called by EUs.

```python
class ScrydexClient:
    def __init__(self, api_key: str, team_id: str) -> None:
        self._api_key = api_key           # backing attribute
        self._session = None              # backing attribute

    @property
    def session(self):
        if self._session is None:
            self._session = self._open_session()
        return self._session

    def get_card(self, card_id: str) -> Card:   # EU-facing: no LU
        ...

    def _open_session(self):                     # class-private: LU
        ...
```

EU-facing methods and attributes never take an LU.

### 5. Shared private logic gets extracted, not promoted

If a class-private method turns out to be needed by another class, **don't** drop the LU and make it a public method. That adds it to the class's public interface just because a sibling needed it.

Move the logic into a backend function instead, and have both classes call it.

```python
# Before: CardsAPI._parse_price() is now needed by SetsAPI too

# After
# scrydex/parsing.py
def parse_price(raw: dict) -> Price:
    ...

# scrydex/cards.py and scrydex/sets.py both call parse_price()
```

### 6. No double-underscore name mangling

Don't use `__name` for privacy. Name mangling exists to avoid name clashes in subclasses, not to hide things, and it makes debugging and testing harder. A single LU is enough.

Dunder methods (`__init__`, `__repr__`, etc.) are unaffected.

### 7. Tests may access anything

Tests can import backend modules and call LU members directly. Never make something public just so it can be tested.

---

## Quick Reference

| Thing | LU? | Visibility decided by |
|---|---|---|
| Package | Never | Named by domain; contents exported or not via `__all__` |
| Module | Never | Named by domain; contents exported or not via `__all__` |
| Class | Never | `scrydex.__all__` |
| Module-level function | Never | `scrydex.__all__` |
| EU-facing method / attribute | Never | It's public |
| Class-private method | `_name` | Used only within its class |
| Backing attribute | `_name` | Managed by the class |
| Subclass hook | `_name` | Overridden, not called by EUs |
| Name mangling (`__name`) | Never | — |

---

## Decision Flow

```
Is it exported from scrydex/__init__.py?
├── Yes → Public. No LU.
└── No
    ├── Is it a package, module, class, or function?
    │   └── Backend. Put it in the module for its domain. No LU.
    └── Is it a method or attribute on a class?
        ├── Used by EUs?                      → No LU.
        ├── Used only inside this class?      → LU.
        ├── Overridden by subclasses?         → LU.
        └── Needed by another class?          → Extract to a backend function.
```

---

## Tradeoff

Nothing in a backend name or path signals that it's backend. IDEs and type checkers won't warn an EU who imports `scrydex.transport.auth.build_headers`, and autocomplete will still suggest it. The contract relies entirely on Rule 1 and documentation:

- The README states that only top-level `scrydex` imports are supported.
- Generated API docs include only names in `scrydex.__all__`.
- Any import path deeper than `scrydex.X` is treated as unsupported, even when it points at a public module like `scrydex.client`.