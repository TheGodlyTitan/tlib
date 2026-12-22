"""Holds the classes an SDK subclasses to declare its API structure.

Two kinds, two modes:

|           | Blocking    | Awaited           | Mounts on              |
|-----------|-------------|-------------------|------------------------|
| Namespace | `Namespace` | `AsyncNamespace`  | a client               |
| Resource  | `Resource`  | `AsyncResource`   | a namespace / resource |

The kinds differ only in where they may be mounted, and `check_mount`
enforces that while the class is being defined. The test an SDK applies:
**can this be reached directly from the client, without going through
another component?** Yes gives a namespace, no gives a resource.

The generic parameter tells a reader what the component is about and has
no effect at run time. `MODEL` sets the default response model, used by any
operation that declares none of its own:

```python
class Servers(Namespace[Server]):
    PATH  = "/servers"
    MODEL = Server
```

Mounting is what makes the same declaration reusable. Binding is what
makes it concrete: `bills.bind(congress=119)` returns a copy holding that
value, makes no request, and leaves the original untouched.
"""
from .declaration import Declaration
from .base import BaseComponent
from .component import SyncComponent
from .async_component import AsyncComponent
from .namespace import Namespace
from .async_namespace import AsyncNamespace
from .resource import Resource
from .async_resource import AsyncResource


__all__ = (
    "AsyncComponent",
    "AsyncNamespace",
    "AsyncResource",
    "BaseComponent",
    "SyncComponent",
    "Declaration",
    "Namespace",
    "Resource",
)
