from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from scrydex.lib import TCG
from scrydex.lib.language_code import LanguageCode
from scrydex.resources import Namespace

from .enums import ListingSort
from .listings import ListingsResource
from .models import PokemonCard, PokemonExpansion, PokemonProduct

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from datetime import timedelta
    from scrydex.clients import Runtime
    from .models import ListingSnapshot
    from .params import (
        PokemonCardParams,
        PokemonExpansionParams,
        PokemonProductParams,
    )


__all__ = (
    "PokemonNamespace",
)


class PokemonNamespace(
    Namespace[PokemonCard, PokemonExpansion, PokemonProduct],
):
    """Pokémon's cards, expansions, sealed products and listings."""

    GAME:            ClassVar[TCG]                    = TCG.POKEMON
    CARD_MODEL:      ClassVar[type[PokemonCard]]      = PokemonCard
    EXPANSION_MODEL: ClassVar[type[PokemonExpansion]] = PokemonExpansion
    PRODUCT_MODEL:   ClassVar[type[PokemonProduct]]   = PokemonProduct

    LANGUAGES: ClassVar[tuple[LanguageCode, ...]] = (
        LanguageCode.ENGLISH,
        LanguageCode.JAPANESE,
    )

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[PokemonCardParams],
        ) -> SearchResults[PokemonCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[PokemonExpansionParams],
        ) -> SearchResults[PokemonExpansion]: ...

        def search_products(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[PokemonProductParams],
        ) -> SearchResults[PokemonProduct]: ...

    def __init__(self, runtime: Runtime) -> None:
        super().__init__(runtime)
        self._listings = ListingsResource(self._game.cards, runtime)

    # ── Listings ─────────────────────────────────────────────────────────────

    async def get_listings(
        self, card_id: str, sort: ListingSort = ListingSort.NEWEST,
    ) -> ListingSnapshot | None:
        """Return a card's stored listings in one order.

        This never asks the API. `discover_listings` does, and the
        snapshot's `updated_at` says how old it is.

        Returns
        -------
        `ListingSnapshot` | `None`
            `None` if none were bought for this card in this order.
        """
        return await self._listings.get(card_id, sort)

    async def discover_listings(
        self,
        card_id: str,
        sort:    ListingSort = ListingSort.NEWEST,
        n:       int = 100,
    ) -> None:
        """Buy a card's first listings, and store them as one snapshot.

        It replaces the snapshot of the same card and order.

        Parameters
        ----------
        n
            How many to keep. Pages are bought whole, so 150 cost two.

        Raises
        ------
        `ValueError`
            If `n` is below 1.
        `StorageRequiredError`
            If storage is disabled.
        `NotFoundError`
            If the API has no such card.
        `LocalOnlyError`
            If the client is offline.
        """
        await self._listings.discover(card_id, sort, n)

    async def refresh_listings(
        self,
        card_id:       str | None = None,
        max_age:       timedelta | None = None,
        max_snapshots: int = 25,
    ) -> int:
        """Buy stored snapshots again, oldest first, each at its own size.

        Parameters
        ----------
        card_id
            Only this card's. `None` considers every card with a snapshot.
        max_age
            Only those neither bought nor tried this recently. One whose card
            could not be bought keeps its listings and their age.
        max_snapshots
            How many to buy at most, whatever their size.

        Returns
        -------
        `int`
            How many were replaced. One whose card the API no longer has is
            kept as it is, and not counted.

        Raises
        ------
        `ValueError`
            If `max_snapshots` is below 1.
        `StorageRequiredError`
            If storage is disabled.
        `LocalOnlyError`
            If the client is offline.
        """
        return await self._listings.refresh(card_id, max_age, max_snapshots)
