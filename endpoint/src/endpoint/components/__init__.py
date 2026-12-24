"""Holds the classes an SDK subclasses to declare its API structure.

One class per mode:

| Blocking   | Awaited         |
|------------|-----------------|
| `Resource` | `AsyncResource` |

`@mount` places a component on a client, or on another component of the
same mode.

The generic parameter tells a reader what the component is about and has
no effect at run time. `MODEL` sets the default response model, used by any
operation that declares none of its own:

```python
class Servers(Resource[Server]):
    PATH  = "/servers"
    MODEL = Server
```

Mounting is what makes the same declaration reusable. Binding is what
makes it concrete: `bills.bind(congress=119)` returns a copy holding that
value, makes no request, and leaves the original untouched.
"""
from .base import (
    COMPONENT_NAMES,
    BaseComponent,
)
from .component import SyncComponent
from .async_component import AsyncComponent
from .resource import Resource
from .async_resource import AsyncResource


__all__ = (
    "COMPONENT_NAMES",
    "AsyncComponent",
    "AsyncResource",
    "BaseComponent",
    "SyncComponent",
    "Resource",
)
