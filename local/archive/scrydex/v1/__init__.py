"""scrydex.py — an unofficial asynchronous Python SDK over the Scrydex API.

Two imports are enough for ordinary work, which is what
docs/reference/architecture.md asks of this module:

```python
from scrydex import Scrydex
from scrydex.pokemon import PokemonCard, CardSupertype
```

``errors`` is exported as a module rather than as names, because
``HTTPError`` and ``TimeoutError`` shadow an ``httpx`` name and a builtin:
they are caught as ``errors.TimeoutError``, qualified, and never imported
unqualified.

``__all__`` is the public API. Anything absent from it may change without a
major version — the cache, the usage manager, the transport and the
resource base among them, all of which are reachable and none of which a
caller constructs.
"""

from __future__ import annotations

from . import errors
from .clients import (
    AbstractClient,
    DomainClient,
    PokemonClient,
    PokemonNamespace,
    Scrydex,
)
from .config import ScrydexConfig
from .models import Image, PaginatedResponse, ScrydexModel
from .usage import Feature, Plan, UsageInfo

__all__ = (
    "errors",
    # Clients
    "Scrydex",
    "PokemonClient",
    "AbstractClient",
    "DomainClient",
    "PokemonNamespace",
    # Configuration and usage
    "ScrydexConfig",
    "Plan",
    "Feature",
    "UsageInfo",
    # Shared models
    "ScrydexModel",
    "Image",
    "PaginatedResponse",
)
