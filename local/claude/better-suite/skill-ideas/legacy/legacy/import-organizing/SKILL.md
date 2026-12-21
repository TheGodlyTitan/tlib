---
name: import-organizing
description: >
  Organize, review, and correct Python imports: grouping, ordering,
  absolute versus relative, TYPE_CHECKING, deferred imports, package
  re-exports, and the module header around them. Use when writing, fixing,
  sorting, or reviewing a Python import block, when adding an import to an
  existing module, when sweeping a whole package whose imports follow the
  sideways/down convention, or when a review flags import order or placement.
metadata:
  version: "1.0.0"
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

**Relative sideways or down, never up. Absolute to climb out.**

A relative import reaches a sibling module or one level down into a
sub-package, and nothing else. Anything above the current package — its
parent, a shared package, another subtree — is reached by its full absolute
path.

```python
# inside project/api/catalog/builder.py
from .store import Catalog

# inside project/plugins/catalog/pages/detail.py
from project.base import CatalogPage      # above this package — absolute
from .embed import DetailEmbed
from project.lib import CardRarity        # lib/__init__.py re-exports it

# leaving the subtree
from project.accounts import AccountService
```

Never write `from <own package>.x import y` where `from .x import y` reaches
the same module.

## Package geometry

The rule above, stated precisely and enforced: **relative imports may only
look sideways or down, never up.** As soon as an import has to climb out of
the current package, it uses the full `<root>.` path.
`scripts/check_imports.py` checks a whole package against it.

### Finding the placeholders

| Placeholder | Meaning |
|---|---|
| `<root>` | the top-level package |
| `<shared>` | the package holding code shared between isolated packages |
| `<isolated>` | sub-packages that must never import each other |

Look them up before running anything: the project's `CLAUDE.md`,
`pyproject.toml`, or docs. If they are not written down, infer `<root>` from
the package layout and **ask the user** for `<isolated>` and `<shared>`.
Never guess which packages are isolated — the answer is a design decision,
not something a directory listing tells you.

*Example, from a TCG SDK: `<root>` is `scrydex`, `<shared>` is `lib`, and
`<isolated>` is `pokemon`, `lorcana`, `mtg`.*

### The rules

| Where is the thing? | How to import it |
|---|---|
| Sibling module | `from .module import X` |
| Sub-package below | `from .subpkg import X` (one level only) |
| Above the current package | `from <root>.module import X` |
| Shared code | `from <root>.<shared> import X` |

| Never | Code | Why |
|---|---|---|
| `from ..anything import X` | IMP001 | Relative imports never go up. |
| `from .subpkg.module import X` | IMP002 | Go through the sub-package's `__init__.py`. |
| `from <root>.pkg.module import X` | IMP003 | Same one-level rule for absolute imports. |
| `from <root> import X` (internally) | IMP004 | The top-level `__init__.py` is for end users, and going through it causes cycles. Only `<root>/__init__.py` itself is exempt. |
| An `<isolated>` package importing from another | IMP005 | Isolated packages share code only through `<shared>`. |
| `from <root>.<own pkg>.x import X` | IMP006 | Inside your own package, use a relative import. |

The rules apply inside `if TYPE_CHECKING:` blocks too. Standard library and
third-party imports are not covered.

### What the script decides, and what you decide

`scripts/check_imports.py` finds every violation and prints a `suggest:` line
for IMP001, IMP002, IMP003 and IMP006. Apply those mechanically. Four things
need judgment:

- **Re-exports.** An IMP002 or IMP003 fix often needs the name added to the
  sub-package's `__init__.py` and to its `__all__`. Re-export only names
  that are actually imported from elsewhere.
- **IMP004.** Decide which package or module the name should come from — the
  script cannot know where a top-level re-export originally came from.
- **IMP005.** **Report only, never fix.** Moving code into `<shared>` is the
  user's design decision.
- **Cycles a fix creates.** **Stop and report.** Do not work around one with
  a function-level import, and do not revert to a two-level import.

### Sweep workflow

1. Work out `<root>`, `<isolated>` and `<shared>`.
2. Run the checker:
   ```bash
   python scripts/check_imports.py <dir containing root> --root <root> \
       --isolated <pkg> <pkg> ... --json
   ```
3. Apply every fix that carries a `suggest`, and add the re-exports those
   fixes need.
4. Fix IMP004 by hand. List IMP005 for the user.
5. Verify — all four, in order:
   ```bash
   python scripts/check_imports.py ...   # exit 0, apart from reported IMP005s
   ruff check <root> --select TID252,I --fix
   python -c "import <root>"             # catches circular imports
   python -m pytest                      # if the project has tests
   ```
6. Report: the files changed, the re-exports added, the IMP005 violations,
   the cycles found, and the output of every verification command.

A project that wants the `..` ban in its own lint:

```toml
[tool.ruff.lint]
extend-select = ["TID252", "I"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"
```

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
- [ ] Under the package-geometry convention, `scripts/check_imports.py` exits 0 apart from reported IMP005s
- [ ] Order is dependency-first, then longest line to shortest
- [ ] Multi-name lists are parenthesized, one per line, trailing comma, longest first
- [ ] `TYPE_CHECKING` holds annotation-only imports and nothing a framework resolves at runtime
- [ ] Every deferred import has one of the three reasons
- [ ] Imports kept for registration or side effects survived
- [ ] `__all__` is a tuple; the module logger comes after it
- [ ] The module imports and the suite passes

## References

- `scripts/check_imports.py` — the package-geometry checker (IMP001–IMP006).
  `--json` for machine-readable output.
- `references/edge-cases.md` — runtime annotation resolution, import side
  effects, cycles, optional dependencies. Read before moving or deleting an
  import.
- `references/packages.md` — `__init__.py`, re-exports, `__all__`,
  wildcards, `__version__`, test modules.
- `references/tooling.md` — ruff, isort, and what to do when a configured
  sorter disagrees with these rules.
