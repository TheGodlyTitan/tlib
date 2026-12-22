# Packages, re-exports, and tests

## `__init__.py`

A package `__init__.py` states the package's public surface. Everything it
imports becomes part of that surface, and is paid for on every import of the
package — so import what the surface needs and nothing more.

Order the re-exports **leaf to root**: the names a reader has to learn
first, in the order they build on each other.

```python
__version__ = "2.0"

from .index  import Index, SearchIndex, normalise
from .models import *
from .store  import Catalog

__all__ = (
    "SearchIndex",
    "normalise",
    "Catalog",
    "Index",
)
```

Align the `import` keyword across a run of same-shaped lines. `__version__`
sits above the re-exports.

## `__all__`

A tuple, not a list — it is a fixed declaration, not a collection something
edits at runtime.

- Declare it in any module with a public surface, and in every package
  `__init__.py`.
- Order it the way the re-exports are ordered, not alphabetically.
- Keep it in step with the imports above it: a name in `__all__` that is not
  imported is an `AttributeError` waiting on a `from package import *`.
- It also silences the "imported but unused" lint on a deliberate
  re-export, which is the honest way to do it.

## Wildcards

`import *` is for package re-export aggregation and nothing else. It is
legitimate in an `__init__.py` pulling in a sibling module that declares its
own `__all__`, and nowhere else. In an application module it hides where a
name came from and defeats every tool that answers that question.

Never use `import *` just to shorten an import block.

## Importing through a sub-package `__init__`

Import from the sub-package itself, not from the module inside it:

```python
from .models import User          # yes
from .models.user import User     # reaches past models/__init__.py (IMP002)
```

Sub-package `__init__.py` files are the package's interface and must be
importable without cycles. If going through one causes a cycle, that's a
design problem to report, not a reason to import deeper.

## Tests

Test modules follow the same rules, with the suite as the unit:

- intra-suite helpers are relative — `from .conftest import build_config`,
  `from ..factories import build_card`
- the code under test and cross-suite helpers are absolute
- `conftest.py` imports are usually side-effectful; see `edge-cases.md`

Do not import a production module into a test only to satisfy an import
convention, and do not add a production dependency to simplify a test
header.
