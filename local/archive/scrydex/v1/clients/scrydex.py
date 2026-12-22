"""The unified client. docs/reference/clients.md "Namespaces".

```python
async with Scrydex(api_key, team_id) as client:
    card  = await client.pokemon.cards.get("sv1-1")
    usage = await client.usage()
```

Every domain the package implements, over one set of infrastructure. In
v1.0 that is one domain, and the shape is the point: a second domain is one
more line in :meth:`_attach` and its own namespace module, not a change
here.
"""

from __future__ import annotations

from .base import AbstractClient
from .pokemon import PokemonNamespace

__all__ = ("Scrydex",)


class Scrydex(AbstractClient):
    """Domain, then resource. Account-level operations are inherited.

    ``usage()``, ``usage_report()``, ``cache`` and the lifecycle all come
    from :class:`AbstractClient`, because they are not game-specific and
    the unified client has nothing to add to them. What it adds is the
    domain namespaces, and nothing else — which is why this class is
    shorter than the docstring above it.
    """

    def _attach(self) -> None:
        self.pokemon = PokemonNamespace(
            self._http, self._cache, self._usage, language=self._config.language
        )
