from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from .enums import ListingSort
from .listings import PokemonListingsResource
from .models import PokemonCard, PokemonExpansion, PokemonProduct
from scrydex.core import Namespace
from scrydex.lib import TCG, LanguageCode

if TYPE_CHECKING:
    from datetime import timedelta
    from typing import Unpack
    from .models import ListingSnapshot
    from .params import (
        PokemonExpansionParams,
        PokemonProductParams,
        PokemonCardParams,
    )
    from scrydex.core import NamespaceHost
    from scrydex.query import SearchResults


__all__ = (
    "PokemonNamespace",
)


class PokemonNamespace(
    Namespace[PokemonCard, PokemonExpansion, PokemonProduct]
):
    """Pokemon's surface: its cards, expansions, products and listings.

    The card, expansion and product calls are `Namespace`'s, which is
    where each is documented. Listings are served for this namespace
    alone, so they are declared here.

    Listings are stored as snapshots rather than as rows, which is why
    they have `discover_listings` and `refresh_listings` where every
    other resource has a sync; `scrydex.pokemon.listings` is where that
    is documented.

    Notes
    -----
    What a sweep of this catalogue costs is recorded in
    ``docs/api-endpoints.md``.
    """

    GAME:            ClassVar[TCG] = TCG.POKEMON
    CARD_MODEL      = PokemonCard
    EXPANSION_MODEL = PokemonExpansion
    PRODUCT_MODEL   = PokemonProduct

    # The one game the API serves a language path for, and these are
    # the two it serves. The shared `scrydex.lib` codes rather than
    # this package's own, because `Namespace.LANGUAGES` is typed
    # against one list for all six TCGs; `scrydex.pokemon.Language` is
    # what a caller passes, and it resolves by member name.
    LANGUAGES:           ClassVar[tuple[LanguageCode, ...]] = (
        LanguageCode.ENGLISH,
        LanguageCode.JAPANESE,
    )

    # The searches are implemented on the base, which cannot type their
    # keywords -- mypy takes no `Unpack` of a type variable -- so these
    # stubs name the params `TypedDict` each one's keywords mean.
    # Annotation-only: nothing is declared at runtime, and both the
    # implementation and its documentation stay on the base.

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

    def __init__(self, client: NamespaceHost) -> None:
        super().__init__(client)
        self._listings = PokemonListingsResource(self)

    # Listings

    # Listings are the one resource with no sync, and the module
    # docstring of `scrydex.pokemon.listings` is where that is
    # documented. They are not bounded by what a publisher releases, so
    # there is no "all of them" to sync: what is stored is a snapshot a
    # caller asked for by name, under one sort order, replaced whole.

    async def get_listings(
        self, card_id: str, sort: ListingSort = ListingSort.NEWEST,
    ) -> ListingSnapshot | None:
        """Return the stored listing snapshot for a card under one sort
        order.

        Reads the database and nothing else, so it never costs a credit.

        Parameters
        ----------
        card_id : `str`
            The card the snapshot is of, such as `"base1-4"`.
        sort : `ListingSort`
            Which snapshot of that card. Half of the row's key, so "the
            100 newest" and "the 50 cheapest" are two snapshots and not
            two views of one.

        Returns
        -------
        `ListingSnapshot` | `None`
            The snapshot, with the listings on `.data` in rank order, or
            `None` if `discover_listings` was never called for this card
            and sort.

        Examples
        --------
        ```
        snapshot = await client.pokemon.get_listings("base1-4")
        if snapshot is not None:
            print(len(snapshot.data), snapshot.updated_at)
        ```
        """
        return await self._listings.get(card_id, sort)

    async def discover_listings(
        self,
        card_id: str,
        sort:    ListingSort = ListingSort.NEWEST,
        n:       int = 100,
    ) -> None:
        """Buy a card's top `n` listings and store them as a snapshot.

        Replaces whatever snapshot stood at that card and sort order.
        The query is stored with the snapshot, so `refresh_listings` can
        replay it rather than be told it again. What a page costs is
        recorded in ``docs/usage.md``.

        Parameters
        ----------
        card_id : `str`
            The card whose listings to buy, such as `"base1-4"`.
        sort : `ListingSort`
            The order to ask for, which is also half the snapshot's key.
            `ListingSort.order_by` holds the ``orderBy`` behind each one.
        n : `int`
            How many listings the snapshot holds. Pages are bought whole
            at a hundred a page, so an `n` of 150 buys two pages.

        Raises
        ------
        `ValueError`
            If `n` is below 1.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `NotFoundError`
            If the API has no card with that ID.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.

        Examples
        --------
        ```
        await client.pokemon.discover_listings(
            card_id="base1-4", sort=ListingSort.CHEAPEST, n=50
        )
        ```
        """
        await self._listings.discover(card_id=card_id, sort=sort, n=n)

    async def refresh_listings(
        self,
        card_id:       str | None = None,
        max_age:       timedelta | None = None,
        max_snapshots: int = 25,
    ) -> int:
        """Buy stored snapshots again, stalest first, and return how
        many were replaced.

        Replaces snapshots that already exist and discovers nothing, so
        a card with no snapshot is not a card this call buys anything
        for.

        Parameters
        ----------
        card_id : `str` | `None`
            Narrow to one card's snapshots. `None`, the default,
            considers every snapshot stored.
        max_age : `timedelta` | `None`
            Only replace snapshots older than this. `None`, the default,
            replaces them whatever their age.
        max_snapshots : `int`
            How many snapshots one call may buy. It caps the snapshots
            and not their size.

        Returns
        -------
        `int`
            How many snapshots were replaced, and `0` where nothing
            stored was stale enough. A result equal to `max_snapshots`
            left stale snapshots behind.

        Raises
        ------
        `ValueError`
            If `max_snapshots` is below 1.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.

        Examples
        --------
        ```
        replaced = await client.pokemon.refresh_listings(
            max_age=timedelta(minutes=30), max_snapshots=25
        )
        ```
        """
        return await self._listings.refresh(
            card_id       = card_id,
            max_age       = max_age,
            max_snapshots = max_snapshots,
        )
