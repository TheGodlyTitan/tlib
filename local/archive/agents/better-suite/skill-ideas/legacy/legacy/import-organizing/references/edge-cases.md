# Edge cases

The cases where moving an import changes behaviour. Read this before
deleting an unused import, moving one under `TYPE_CHECKING`, or lifting one
out of a function.

## Annotations a framework resolves at runtime

`from __future__ import annotations` turns annotations into strings, which
is what makes `TYPE_CHECKING` safe. It does not help anything that reads
those annotations back at runtime, because resolution needs the real object
in the module namespace.

Import at the **top level**, even when the name appears only in an
annotation, when the annotation is read by:

- `typing.get_type_hints()`, anywhere — directly, or inside a library
- a validation or serialization model (Pydantic, attrs, msgspec, dataclasses
  with converters)
- a dependency-injection container resolving by annotation
- a schema or form generator
- a command, route, or handler framework that builds its signature from
  annotations (CLI argument parsers, web routers, bot command frameworks)
- a decorator that inspects `__annotations__` at decoration time

The failure is a `NameError` at import or first call, and it does not appear
until that path runs. When in doubt, leave the import at the top level: a
top-level import of a type that turns out to be annotation-only costs
nothing but an import.

## Imports kept for side effects

An import can be the mechanism rather than a reference. Removing it because
no symbol uses it breaks the program silently:

- a subclass registry populated at class-definition time
- decorator-based registration (routes, commands, tasks, event handlers,
  signal receivers)
- plugin or extension discovery that relies on the module being imported
- a module that mutates configuration or installs a hook at import time
- `conftest.py` and fixture or plugin modules

Before deleting an apparently unused import, grep the imported name and read
the module it names. If it registers anything, keep it and say why:

```python
from . import handlers  # noqa: F401 — registers the event handlers
```

## Cycles

A cycle is a design signal first and an import problem second. In order of
preference:

1. Move the shared thing to a module both sides can import.
2. Put the annotation-only half under `TYPE_CHECKING`.
3. Defer the import into the function that needs it.

Only the first is the actual fix; the other two are header changes. Never
resolve a cycle by reordering the header and hoping — an order that happens
to work is not a rule the next reader can follow.

A cycle that an import-convention fix creates is a **stop-and-report**. List
it — the modules involved and the import chain between them — and hand it
back. Do not work around it with a deeper import, a function-level import,
or by reverting the fix.

## Optional dependencies

Guard the narrowest thing, catch only `ImportError`, and make the failure
legible at the point of use rather than at import:

```python
try:
    import orjson as _json
except ImportError:
    import json as _json
```

When there is no fallback, raise where the feature is requested, not at
import time:

```python
def to_frame():
    try:
        import pandas
    except ImportError as exc:
        raise RuntimeError("the frame export needs pandas installed") from exc
```

Do not wrap a required dependency in `try` / `except ImportError`. A missing
required dependency should fail loudly at import.

## Conditional and platform imports

Platform or version branching belongs at module level, not inside a
function:

```python
import sys

if sys.platform == "win32":
    from .windows import open_console
else:
    from .posix import open_console
```

Both branches must bind the same names, so the rest of the module never
branches again.

## Shadowing and re-import

- Never name a module after a stdlib module inside an importable package.
- `import x.y` and `from x import y` bind different names; swapping one for
  the other changes every use site.
- A deferred import on a hot path pays a module-cache lookup every call.
  Cheap, but not free — that is the "measured cost" bar in the core rules.
