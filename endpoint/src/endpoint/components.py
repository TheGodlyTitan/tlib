"""Holds the four classes an SDK subclasses to declare its API structure.

Two kinds, two modes:

|           | Blocking    | Awaited           | Mounts on              |
|-----------|-------------|-------------------|------------------------|
| Namespace | `Namespace` | `AsyncNamespace`  | a client               |
| Resource  | `Resource`  | `AsyncResource`   | a namespace / resource |

The kinds differ only in where they may be mounted, and `check_mount`
enforces that while the class is being defined. The test an SDK applies:
**can this be reached directly from the client, without going through
another component?** Yes gives a namespace, no gives a resource.

The generic parameter is the component's default response model, used by
any operation that declares none of its own:

```python
class Servers(Namespace[Server]):
    PATH = "/servers"
```
"""
from __future__ import annotations

from .runtime import (
    AsyncComponent,
    SyncComponent,
)


__all__ = (
    "AsyncNamespace",
    "AsyncResource",
    "Namespace",
    "Resource",
)


class Namespace[ModelT](SyncComponent):
    """A blocking component mounted directly on a client.

    Subclass it, set `PATH` or let the mount declare one, and declare
    operations with `@operation` and children with `@resource`.
    """


class Resource[ModelT](SyncComponent):
    """A blocking component mounted beneath a namespace or resource.

    Identical to `Namespace` in every way but where it may be mounted. A
    resource receives its parent's bound path parameters, so it does not
    restate them.
    """


class AsyncNamespace[ModelT](AsyncComponent):
    """An awaited component mounted directly on a client.

    The async twin of `Namespace`. Declare its operations with
    `@async_operation`; `@resource` mounts work unchanged.
    """


class AsyncResource[ModelT](AsyncComponent):
    """An awaited component mounted beneath a namespace or resource.

    The async twin of `Resource`.
    """
