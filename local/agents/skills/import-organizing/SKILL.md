---
name: import-organizing
description: >
  Organize, review, and correct Python imports: grouping, ordering,
  absolute versus relative, TYPE_CHECKING, deferred imports, package
  re-exports, and the module header around them. Use when writing, fixing,
  sorting, or reviewing a Python import block, when adding an import to an
  existing module, or when a review flags import order or placement.
---

# Import Organizing

An import block is read far more often than it is written. These rules make
it scannable: the same shape in every module, so a reader finds what they
came for by position rather than by search.

This skill is the standard. It does not adopt the surrounding codebase's
habits, and a module that already disagrees is a module to correct, not a
precedent to follow. The one thing that outranks it is a sorter the project
enforces mechanically — see `references/tooling.md`.

## The header

Every module's top follows one shape:

```python
"""Optional module docstring."""
from __future__ import annotations
from typing import TYPE_CHECKING
from types import MappingProxyType
from time import perf_counter
from datetime import date
import logging

import httpx
from pydantic import BaseModel

from project.errors import AccountError
from project.services import (
    AccountService,
    CardService,
    Service,
)

from .models import (
    UserRecord,
    User,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from project.types import AccountOptions
    from .local_types import RecordKey


__all__ = (
    "MyModuleClass",
)


LOG = logging.getLogger(__name__)
```

## Groups

Four groups, one blank line between them, in this order:

1. **stdlib** — `from __future__ import annotations` first, then
   `from typing import ...`, then the remaining `from x import y` lines,
   then bare `import x` lines. No blank line inside the group.
2. **third-party** — anything installed from outside the project. Bare
   `import x` goes last here too.
3. **first-party absolute** — one blank-line-separated block per source
   package.
4. **relative** — everything from the current package.

`from __future__ import annotations` belongs in every module that carries
annotations. A pure re-export `__init__.py` with none of its own omits it.

## Relative vs absolute

**Relative inside your own unit, at any depth. Absolute to leave it.**

The unit is the subtree that ships and moves as one piece — normally a
top-level package. Where a subtree is loaded independently of its siblings,
a plugin or an extension, that subtree is its own unit: it reaches its own
modules relatively and everything else, its parent included, absolutely.

```python
# inside project/api/catalog/builder.py
from .store import Catalog

# inside project/plugins/catalog/pages/detail.py — the plugin is the unit
from ..base import CatalogPage
from .embed import DetailEmbed
from project.lib.enums import CardRarity

# leaving the unit
from project.accounts import AccountService
```

Never write `from <own_unit>.x import y` where `from .x import y` reaches
the same module.

## Order within a group

Order by **dependency, then by descending line length** for whatever is
left. Never alphabetical — alphabetical order carries no information a
reader can use.

```python
from .declarative import Base          # the thing the others need
from .mixins import TimestampMixin
from .columns import StringEnum
```

A list whose order already means something keeps it: registration order,
build order, the order a reader must learn the names in.

## Multi-name imports

Parenthesized, one name per line, trailing comma, **longest name to
shortest**.

```python
from project.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    BanRepository,
)
```

## TYPE_CHECKING

The last block before `__all__`. No blank lines inside it, same group order
as above. Annotation-only names from `typing` and `collections.abc`
(`Iterable`, `Sequence`, `Mapping`, `Callable`) live here; `TYPE_CHECKING`
itself is a runtime import and stays in the stdlib group.

A type that a framework resolves at runtime is **not** annotation-only even
when it appears only in an annotation. See `references/edge-cases.md`.

## Deferred imports

A function-level import needs one of three reasons. Anything else goes at
the top of the module.

- **Breaking a cycle** — typically between a package `__init__` and its
  submodules.
- **An optional dependency**, with a fallback or a clear error when the
  feature is requested.
- **A measured import cost** you have actually measured, on a path that
  usually does not run.

Write the reason as a comment when it is not obvious from the line itself.

## Workflow

1. **Read the whole header** before changing a line of it, plus the module's
   `__init__.py` if the file is a package member.
2. **Classify** every import: stdlib, third-party, first-party, relative,
   annotation-only, deferred.
3. **Find the unit boundary** — the subtree this module belongs to — and fix
   any absolute import that points inside it.
4. **Place** the groups, order within them, and format multi-name lists.
5. **Check the hazards** in `references/edge-cases.md` before deleting an
   unused import, moving one under `TYPE_CHECKING`, or moving one out of a
   function.
6. **Verify** the module still imports and the suite still passes:
   `python -c "import <module>"`, then the project's test command. An import
   change that is not executed is not verified.
7. **Stay in the header.** Nothing below the imports changes, and no other
   module's header changes, unless that was the request.

## Checklist

- [ ] `from __future__ import annotations` is the first import
- [ ] Four groups, one blank line between, bare `import x` last in each
- [ ] Nothing inside the unit is imported by its absolute path
- [ ] Order is dependency-first, then longest line to shortest
- [ ] Multi-name lists are parenthesized, one per line, trailing comma, longest first
- [ ] `TYPE_CHECKING` holds annotation-only imports and nothing a framework resolves at runtime
- [ ] Every deferred import has one of the three reasons
- [ ] Imports kept for registration or side effects survived
- [ ] `__all__` is a tuple; the module logger comes after it
- [ ] The module imports and the suite passes

## References

- `references/edge-cases.md` — runtime annotation resolution, import side
  effects, cycles, optional dependencies. Read before moving or deleting an
  import.
- `references/packages.md` — `__init__.py`, re-exports, `__all__`,
  wildcards, `__version__`, test modules.
- `references/tooling.md` — ruff, isort, and what to do when a configured
  sorter disagrees with these rules.
