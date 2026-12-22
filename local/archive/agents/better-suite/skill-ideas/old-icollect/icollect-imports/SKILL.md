---
name: icollect-imports
description: >
  Organize the import block of any iCollect Python module 
  group order, relative vs absolute, TYPE_CHECKING, 
  deferred imports, star re-exports. Use when writing, 
  fixing, or reviewing an import block, or when asked to 
  "sort" or "fix" imports.
---

# iCollect Import Organization

No isort or ruff config exists in this repo. These rules are the only enforcement,
so apply them by hand.

## Canonical header

```python
"""
Optional module docstring.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from types import MappingProxyType
from time import perf_counter
from datetime import date
import logging

from database.repositories import (
    SeriesRepository,
    ExpansionRepository,
    SetRepository,
    CardRepository,
    PrintRepository,
)

from ..errors import CatalogIntegrityError

from .index import Index, SearchIndex
from .store import Catalog
from .models import (
    CardStats,
    PrintStats,
    Category,
    Series,
    Expansion,
    Set,
    Card,
    Print,
)

if TYPE_CHECKING:
    from typing import Iterable, Mapping
    from lib.enums import SeriesCategory
    from database.types import AsyncSession


__all__ = (
    "CatalogBuilder",
)


LOG = logging.getLogger(__name__)
```

## Groups

Four groups, separated by one blank line, in this order:

1. **stdlib** — `from __future__ import annotations` first, then `from typing import ...`,
   then the remaining `from x import y` lines, then bare `import x` lines last.
   No blank line anywhere inside this group.
2. **third-party** — `discord`, `sqlalchemy`, `pydantic`, `yaml`, `pytest`.
   Bare `import x` goes last here too (`from discord.ext import commands` /
   `from discord import app_commands` / `import discord`).
3. **first-party absolute** — one blank-line-separated block per source package.
4. **relative** — everything from the current package.

`from __future__ import annotations` belongs in every module carrying annotations.
A pure re-export `__init__.py` with no annotations of its own omits it.

## Relative vs absolute

**Relative for anything inside your own unit, at any depth. Absolute to leave it.**

The unit is the top-level package under `icollect/` (`lib`, `bot`, `utils`,
`database`, `pools`), except under `bot/cogs/`, where the unit is the individual
cog: a cog reaches its own modules relatively and everything else in `bot/`,
`api/` and `lib/` by its absolute path.

```python
# inside icollect/api/content/catalog/builder.py
from .store import Catalog

# inside icollect/bot/ui/pages/catalog/card_catalog/page.py
from ....types import CatalogOptions
from ..base import CatalogPage
from .embed import CardCatalogEmbed

# inside icollect/database/repositories/content/cards.py
from ...models import Card
from ..repository import SoftDeleteRepository

# leaving the unit
from lib.enums import CardRarity
from api.accounts import AccountService
```

Never write `from <own_package>.x import y` when `from .x import y` reaches the same
module. Known stragglers predate this rule: `icollect/lib/`, `icollect/bot/checks/*`
and `icollect/database/repositories/*`. Fix one when you are already editing its header;
do not sweep them.

## Order within a group

Order by **dependency, then by descending line length** for the leftovers. Never
alphabetical.

```python
from .declarative import Base    # base first
from .mixins import TimestampMixin
from .columns import StringEnum
```

`icollect/api/content/__init__.py`, `icollect/database/models/__init__.py` and
`icollect/api/content/catalog/models/__init__.py` are the reference: leaf to
root, in the order a reader has to learn them.

## Multi-name imports

Parenthesized, one name per line, trailing comma, **longest name to shortest**.

```python
from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    BanRepository,
)
```

A list with a meaningful order keeps it instead. Re-export lists, build order,
and menu order all override the ladder.

## TYPE_CHECKING Guard

Last block before `__all__`, no blank lines inside, same group order as above.
Annotation-only `typing` names (`Iterable`, `Sequence`, `Mapping`, `Callable`) live
here; `TYPE_CHECKING` itself is the runtime import.

> **Exception:** discord.py resolves slash command parameter annotations with
> `get_type_hints()` at class definition time. Any type used as a slash command
> parameter must be imported at the top level, even if it appears only in annotations.

## Deferred imports

A function-level import needs one of exactly two reasons. Anything else goes at the top.

- **Breaking a cycle** between a package `__init__` and its submodules. This is why
  every extension's `setup()` imports its cogs inside the function.
- **An optional dependency**, wrapped in `try` / `except ImportError` with a fallback
  (`api/content/catalog/builder.py` and `pympler`).

## `__init__.py`

`import *` is for package re-export aggregation and nothing else. `__version__` sits
above the re-exports. Align the `import` keyword across a run of same-shaped lines.

```python
__version__ = "2.0"

from .index   import Index, SearchIndex, normalise
from .models  import *
from .store   import Catalog
```

## Tests

Same rules. Intra-suite helpers are relative (`from .conftest import build_config`,
`from ..factories import build_card`); production code and cross-suite helpers are
absolute.

## Checklist

- [ ] `from __future__ import annotations` is the first import
- [ ] Four groups, one blank line between, bare `import x` last in each
- [ ] Nothing inside the unit is imported by its absolute path
- [ ] Multi-name lists are parenthesized, one per line, trailing comma, longest first
- [ ] Annotation-only imports are under `TYPE_CHECKING`, slash command param types are not
- [ ] Every function-level import breaks a cycle or guards an optional dependency
- [ ] `__all__` is a tuple; `LOG = logging.getLogger(__name__)` comes after it
