"""Holds the two clients an SDK subclasses, and what they own.

A client owns the host, the credentials, the transport, the model
adapter and the lifetime of all of it. It hands every mounted namespace
a `Runtime` carrying those, and does nothing else: it builds no URLs and
decodes no bodies.

An SDK declares its host and mounts on a subclass:

```python
class Minecraft(AsyncClient):
    HOST = "https://api.minecraft.com/v1"

    @namespace()
    def servers(self) -> Servers: ...
```
"""
from .options import ClientOptions
from .base import (
    CLIENT_NAMES,
    BaseClient,
)
from .client import Client
from .async_client import AsyncClient


__all__ = (
    "ClientOptions",
    "CLIENT_NAMES",
    "AsyncClient",
    "BaseClient",
    "Client",
)
