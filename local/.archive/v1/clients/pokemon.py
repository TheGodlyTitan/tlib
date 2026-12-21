"""The Pokémon client, and the namespace it shares with ``Scrydex``.

One module per domain, which is where the resource list for that domain is
written down — once, in :class:`PokemonNamespace`, so the two ways a caller
reaches a Pokémon resource cannot drift apart.
"""

from __future__ import annotations

from ..cache import CacheManager
from ..http import HTTPClient
from ..pokemon.resources import (
    PokemonCardsResource,
    PokemonExpansionsResource,
    PokemonListingsResource,
    PokemonSealedResource,
)
from ..usage import UsageManager
from .domain import DomainClient

__all__ = ("PokemonClient", "PokemonNamespace")


class PokemonNamespace:
    """The Pokémon resources over one client's infrastructure.

    This is what ``Scrydex.pokemon`` holds and what ``PokemonClient``
    attaches, which is the whole reason it exists: clients.md requires
    ``client.pokemon.cards`` and ``PokemonClient(...).cards`` to be the
    same resource with the same methods, and the cheapest way to keep that
    true is for there to be one list of resources rather than two that have
    to agree.

    It constructs nothing of its own. The transport, the cache and the
    usage manager belong to the client and are handed down.
    """

    domain = "pokemon"

    def __init__(
        self,
        http: HTTPClient,
        cache: CacheManager,
        usage: UsageManager,
        *,
        language: str | None = None,
    ) -> None:
        self.cards = PokemonCardsResource(http, cache, usage, language=language)
        self.expansions = PokemonExpansionsResource(
            http, cache, usage, language=language
        )
        self.sealed = PokemonSealedResource(http, cache, usage, language=language)
        self.listings = PokemonListingsResource(
            http, cache, usage, language=language
        )


class PokemonClient(DomainClient):
    """Pokémon resources only.

    ```python
    async with PokemonClient(api_key, team_id) as client:
        card = await client.cards.get("sv1-1")
    ```

    The four resources are attributes rather than anything resolved on
    demand, which is also how a resource the domain does not serve fails:
    ``client.price_history`` is an ``AttributeError`` from Python, raised
    without a request and without a credit.
    """

    domain = "pokemon"

    def _attach(self) -> None:
        namespace = PokemonNamespace(
            self._http, self._cache, self._usage, language=self._config.language
        )
        self.cards = namespace.cards
        self.expansions = namespace.expansions
        self.sealed = namespace.sealed
        self.listings = namespace.listings
