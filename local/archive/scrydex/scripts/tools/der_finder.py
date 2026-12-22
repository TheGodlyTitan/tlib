"""
This tool is used for two purposes
    - Tracking & Reporting SDK-API DER(s)
    - Acting as an EU with the Scrydex client, to use its functionality.

Every DER has a docstring disclosing what the data inconsistency is, and a
method that counts or retrieves every card part of that inconsistency. The
method searches the way a caller would -- `local=True`, so a run is free
and buys nothing -- which is the second purpose: a DER the client cannot
express is a gap in the query surface, and saying so is the finding.

DERs go through 3 stages:

[Tracked]
    Found by the SDK and recorded in `docs/data-error-reports.md`. The SDK
    carries whatever workaround keeps a caller from seeing it -- an enum
    alias, a coercion -- so tracked does not mean the caller is affected.
[Reported]
    Sent up the chain to the API maintainers.
[Fixed]
    The API serves the expected value. `der_check.py` is what proves it,
    because it asks the API rather than the database; once it reports a
    DER fixed the workaround can go, and the row here with it.

A workaround is also what hides a DER from this tool. Where the SDK
normalises the bad value before a model holds it, no search and no
attribute reaches it -- `der_check.py` keeps the raw payload for exactly
those, and a method here says so rather than reporting a count it cannot
take.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import logging

from scrydex import (
    ScrydexConfig,
    Scrydex,
    Domain,
    mtg,
    one_piece,
    pokemon,
    lorcana,
    gundam
)
from scrydex.query import any_of, exact, missing
from scrydex.utils import setup_logging

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from typing import Any
    from pydantic import BaseModel
    from scrydex.query import SearchResults


LOG = logging.getLogger("scrydex.scripts")

type Finder = Callable[..., Awaitable[None]]
"""One DER's method: finds every record the error affects, and says so."""


def domain(value: Domain) -> Callable[[Finder], Finder]:
    """Declare which namespace of the client a finder searches through."""
    def mark(finder: Finder) -> Finder:
        finder.domain = value
        return finder
    return mark


def model(value: type[BaseModel]) -> Callable[[Finder], Finder]:
    """
    Declare which model a finder queries.

    The model is what `DERFinder.find` builds the query from, and its
    name is which search runs: a `*Card` searches cards, a `*Expansion`
    expansions, a `*Product` products.
    """
    def mark(finder: Finder) -> Finder:
        finder.model = value
        return finder
    return mark


class DERFinder(Scrydex):
    """
    Every tracked DER, one finder each.

    Adding one is a method named after the DER, declaring the domain it
    reads and the model it queries -- the DER itself belongs in
    `docs/data-error-reports.md`::

        @domain(Domain.ONE_PIECE)
        @model(one_piece.OnePieceCard)
        async def der_003(self) -> None:
            '''`colors` holds "green" rather than "Green".'''
            await self.report(
                affected = self.find(colors=one_piece.Color.GREEN_LOWER),
                expected = self.find(colors=one_piece.Color.GREEN),
            )

    The two declarations are what `find` resolves the search from, so a
    finder writes the query and nothing else. Where the client cannot
    express the DER, the finder writes its own walk over `find` and says
    what it could not reach; where it cannot reach it at all, it says
    that instead of reporting a count -- DER-001, DER-011 and DER-014.

    Removing one is deleting the method.
    """

    _finder: Finder
    """
    The DER being run, which `find` and `der` read their declarations
    from. Set by `run`, which is how a finder is called.

    ponytail: so `await client.der_003()` on its own raises rather than
    running -- go through `run`. Have the decorators wrap the method and
    set this if that ever bites.
    """

    @property
    def der(self) -> str:
        """The running DER, named as `docs/data-error-reports.md` writes it."""
        return f"DER-{self._finder.__name__.removeprefix('der_')}"

    def find(self, **terms: Any) -> SearchResults[Any]:
        """
        The records matching `terms`, from the database and for free.

        The declared domain picks the namespace and the declared model
        picks both the query and the search it is answered by.

        Parameters
        ----------
            The fields to filter by, handed straight on to the
            domain's own `search_cards`. The declared model is what
            decides which of the three answers.

        Returns
        -------
        `SearchResults[Any]`
            The matches, read once -- a second walk calls `find` again.
        """
        namespace = getattr(self, self._finder.domain.package)
        match self._finder.model.__name__:
            case name if name.endswith("Card"):
                return namespace.search_cards(**terms, local=True)
            case name if name.endswith("Expansion"):
                return namespace.search_expansions(
                    **terms, local=True
                )
            case name if name.endswith("Product"):
                return namespace.search_products(**terms, local=True)
            case name:
                raise TypeError(f"no search reaches {name}")

    async def report(
        self,
        affected: SearchResults[Any],
        expected: SearchResults[Any] | None = None,
    ) -> int:
        """
        Log every record a DER affects, and one record of the shape it
        should have taken.

        Parameters
        ----------
        affected : `SearchResults[Any]`
            The matches the DER is present on, counted as they are read.
        expected : `SearchResults[Any]` | `None`
            Where the right value is held, for the contrast. Only the
            first match is read.

        Returns
        -------
        `int`
            How many records the DER affects, for a finder whose
            docstring names a number to compare against.
        """
        count = 0
        async for record in affected:
            count += 1
            LOG.info(f"[{self.der}]: Affected: {record.name} (ID: {record.id})")
        LOG.info(f"[{self.der}]: {count} Affected")

        if expected is not None:
            record = await expected.first()
            if record is not None:
                LOG.info(
                    f"[{self.der}]: Expected: {record.name} (ID: {record.id})"
                )
        return count

    async def run(self, *finders: Finder) -> None:
        """
        Run the finders given, or every DER this class declares.

        Parameters
        ----------
        *finders : `Finder`
            The methods to run, as ``client.run(client.der_003)``. None
            runs the lot, in declaration order.
        """
        for finder in finders or self._declared():
            self._finder = finder
            await finder()

    def _declared(self) -> tuple[Finder, ...]:
        """Every finder declaring a domain, bound, in declaration order."""
        return tuple(
            getattr(self, name)
            for name, value in vars(type(self)).items()
            if hasattr(value, "domain")
        )

    # ———— Lorcana —————————————————————————————————————————————————————————————
    
    @domain(Domain.LORCANA)
    @model(lorcana.LorcanaCard)
    async def der_001(self) -> None:
        """
        `Card.legalities` follows irregular schema: uses the term "legality" rather than the standard 'status'
        """
        # `legalities` is a sub-model no query path reaches through, so
        # there is no query to write: the affected card has to be read
        # out and looked at, the way DER-011 is.
        LOG.warning(f"[{self.der}]: No query reaches `legalities`, so no count")
        
    @domain(Domain.LORCANA)
    @model(lorcana.LorcanaCard)
    async def der_002(self) -> None:
        """'ITI-4A' Card is duplicate of existing card 'ITI-4a'"""
        # Searched rather than fetched by ID: `get_card` pays a credit
        # for a card the database does not hold, and a count of two is
        # what says the duplicate is there.
        await self.report(
            affected = self.find(id=any_of("ITI-4a", "ITI-4A")),
        )
        
    # ———— Pokemon —————————————————————————————————————————————————————————————
    
    @domain(Domain.POKEMON)
    @model(pokemon.PokemonCard)
    async def der_011(self) -> None:
        """
        `Card.evolves_from` while `Card.expansion.is_online_only` contains a string rather than the expected list
        """
        # Which shape arrived is a Python check and not a query term,
        # and the check reports 0: `StrList` wraps a bare string into a
        # list before the model holds it, so the walk below is the
        # population and `der_check.py` is what sees the error, on the
        # raw payload.
        affected = 0
        async for card in self.find(expansion={"is_online_only": True}):
            if isinstance(card.evolves_from, str):
                affected += 1
                LOG.info(f"[{self.der}]: Affected: {card.name} (ID: {card.id})")

        LOG.info(
            f"[{self.der}]: {affected} Affected of the online-only rows, "
            f"not distinguishable through the client"
        )

        async for card in self.find(expansion={"is_online_only": False}):
            if isinstance(card.evolves_from, list) and card.evolves_from:
                LOG.info(f"[{self.der}]: Expected: {card.name} (ID: {card.id})")
                break
    
    @domain(Domain.POKEMON)
    @model(pokemon.PokemonCard)
    async def der_013(self) -> None:
        """
        `Card.translation.en.rarity` holds the string "None" rather than
        the expected `null`.

        [Affected]: 23 -- every card of `sag_ja`
        """
        # The affected cards are `ja` with no rarity of their own, which
        # is what narrows the walk: 3,937 rows rather than 22,389. The
        # divergence itself is in `translation`, a dict keyed by
        # language code rather than a sub-model, so `_resolve` reaches
        # no further and the filter is a Python one.
        japanese_without_rarity = {
            "rarity": missing(),
            "language_code": pokemon.LanguageCode.JAPANESE,
        }

        affected = []
        async for card in self.find(**japanese_without_rarity):
            english = (card.translation or {}).get("en")
            if english is not None and english.rarity == "None":
                affected.append(card.id)
                LOG.info(f"[{self.der}]: Affected: {card.name} (ID: {card.id})")

        LOG.info(f"[{self.der}]: {len(affected)} Affected")

        # A card whose own rarity is absent and whose translation agrees
        # by being absent too, which is the shape the 23 should take.
        async for card in self.find(**japanese_without_rarity):
            english = (card.translation or {}).get("en")
            if english is not None and english.rarity is None:
                LOG.info(f"[{self.der}]: Expected: {card.name} (ID: {card.id})")
                break

    @domain(Domain.POKEMON)
    @model(pokemon.PokemonCard)
    async def der_014(self) -> None:
        """
        `Card.translation.en.rarity` translates 「シークレットレア」 as
        "Secret Rare" on one card and "Rare Secret" on the other eight.

        [Affected]: 1 -- `pcg3_ja-85`

        Not countable through the client. `Rarity.__aliases__` resolves
        both spellings to `Rarity.RARE_SECRET`, so every one of the nine
        cards reports the same member and the odd one out is
        indistinguishable; the raw value is in `translation`, which no
        query path reaches. What this method can do is walk the
        population and say which card the derivation sweep named --
        `scripts/integity/pokemon.py`, which reads the stored payload
        and so does see it.
        """
        # The stored value is the ja spelling: an alias is applied when
        # a model validates and takes no part in the SQL, so querying
        # `Rarity.RARE_SECRET` here would match the 327 `en` cards and
        # none of these nine.
        population = 0
        async for card in self.find(
            rarity=exact("シークレットレア")
        ):
            population += 1
            if card.id == "pcg3_ja-85":
                LOG.warning(f"[{self.der}]: Affected: {card.name} (ID: {card.id})")
            else:
                LOG.info(f"[{self.der}]: Expected: {card.name} (ID: {card.id})")

        LOG.info(
            f"[{self.der}]: 1 Affected of {population}, "
            f"not distinguishable through the client"
        )

    @domain(Domain.POKEMON)
    @model(pokemon.PokemonCard)
    async def der_015(self) -> None:
        """
        `Card.rarity` and `Card.rarity_code` hold "Rare Holo ☆" rather
        than the expected "Rare Holo Star", which 16 other `ja` cards of
        the same rarity use.

        [Affected]: 5
        """
        # `rarity` is aliased to `Rarity.RARE_HOLO_STAR` and so says
        # nothing, but `RarityCode` has no such alias -- the code is
        # where this DER stays visible, and a top-level field a query
        # reaches.
        await self.report(
            affected = self.find(rarity_code=exact("Rare Holo ☆")),
            expected = self.find(
                rarity_code=exact("Rare Holo Star"),
                language_code=pokemon.LanguageCode.JAPANESE,
            ),
        )

    @domain(Domain.POKEMON)
    async def der_017(self) -> None:
        """
        [BROKEN]
        Multiple expansions have a 0 `expansion.total` value, where a non-zero value is expected.
        
        [Affected]: 3
        [Expansions]:
            - "Southern Islands" (ID: `si_ja`) | `18`
        """
        async for expansion in self.pokemon.search_expansions(total=0):
            cards = await self.pokemon.get_expansion_cards(expansion.id)
            LOG.info(f"[DER-017]: Expansion: {expansion.name} (ID: {expansion.id}) | Expected: {expansion.total} | Actual: {len(cards)}")
        
        
    # ———— Magic: The Gathering ————————————————————————————————————————————————
    
    @domain(Domain.MTG)
    @model(mtg.MTGCard)
    async def der_008(self) -> None:
        """
        `Card.type` contains "instant" (lowercase) rather than expected "Instant"
        """
        await self.report(
            affected = self.find(type=mtg.CardType.ERROR_INSTANT_LOWER),
            expected = self.find(type=mtg.CardType.INSTANT),
        )
    
    @domain(Domain.MTG)
    @model(mtg.MTGCard)
    async def der_009(self) -> None:
        """
        `Card.type` contains "pLAnE" (odd casing) rather than expected "Plane"
        """
        await self.report(
            affected = self.find(type=mtg.CardType.ERROR_PLANE_CASE),
            expected = self.find(type=mtg.CardType.PLANE),
        )
    
    @domain(Domain.MTG)
    @model(mtg.MTGCard)
    async def der_010(self) -> None:
        """
        `Card.keyword` contains "Family gathering" (lowercase "G") rather than expected "Family Gathering"
        """
        await self.report(
            affected = self.find(keywords=mtg.Keyword.ERROR_FAMILY_GATHERING),
            expected = self.find(keywords=mtg.Keyword.FAMILY_GATHERING),
        )
                
    # ———— One Piece ———————————————————————————————————————————————————————————
    
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_003(self) -> None:
        """
        `Card.color` contains "green" (lowercase) rather than expected "Green"
        """
        await self.report(
            affected = self.find(colors=one_piece.Color.GREEN_LOWER),
            expected = self.find(colors=one_piece.Color.GREEN),
        )
        
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_004(self) -> None:
        """
        `OnePieceCard.rarity` contains "" (empty string) rather than expected None or a real rarity.
        [Affected]: 92
        """
        await self.report(
            affected = self.find(rarity=one_piece.Rarity.ERROR_EMPTY),
            expected = self.find(type=one_piece.CardType.DON),
        )
        
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_005(self) -> None:
        """
        `Card.attribute` contains "slash" (lowercase) rather than expected "Slash"
        """
        await self.report(
            affected = self.find(attribute=one_piece.Attribute.ERROR_SLASH_LOWER),
            expected = self.find(attribute=one_piece.Attribute.SLASH),
        )
  
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_006(self) -> None:
        """
        `Card.attribute` contains "Slash / Wisdom" (divider spacing) rather than expected "Slash/Wisdom"
        """
        await self.report(
            affected = self.find(attribute=one_piece.Attribute.ERROR_SLASH_WISDOM),
            expected = self.find(attribute=one_piece.Attribute.SLASH_WISDOM),
        )
    
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_007(self) -> None:
        """
        `Card.subtype` contains "SMILE" (uppercase) rather than expected "Smile"
        """
        await self.report(
            affected = self.find(subtypes=one_piece.Subtype.ERROR_SMILE_UPPER),
            expected = self.find(subtypes=one_piece.Subtype.SMILE),
        )
        
    @domain(Domain.ONE_PIECE)
    @model(one_piece.OnePieceCard)
    async def der_012(self) -> None:
        """
        `Card.attribute` contains "? " (extra spacing) rather than expected "?"
        """
        await self.report(
            affected = self.find(
                attribute=one_piece.Attribute.ERROR_WILDCARD_FULLWIDTH
            ),
            expected = self.find(attribute=one_piece.Attribute.WILDCARD),
        )
    
    # ———— Gundam ——————————————————————————————————————————————————————————————

    @domain(Domain.GUNDAM)
    @model(gundam.GundamCard)
    async def der_016(self) -> None:
        """
        `Card.rarity` contains "Unknown" where `Card.rarity_code` is
        "LKC", "LKU" or "LKR", rather than the expected "Link Common",
        "Link Uncommon" or "Link Rare".

        [Affected]: 12 -- every Link card, all of them in GD05
        """
        # Both fields are top-level and neither is aliased, so the DER
        # is queryable exactly as it arrived. There is no card to show
        # the contrast on: the three Link names are served on nothing,
        # which is what the second count says rather than asserts, and
        # `Rarity.LEGEND_RARE` stands in as the shape a two-letter code
        # takes when the API does name it.
        await self.report(
            affected = self.find(rarity=gundam.Rarity.UNKNOWN),
            expected = self.find(rarity=gundam.Rarity.LEGEND_RARE),
        )
        named = await self.find(
            rarity=any_of(
                gundam.Rarity.LINK_COMMON,
                gundam.Rarity.LINK_UNCOMMON,
                gundam.Rarity.LINK_RARE,
            )
        ).to_list()
        LOG.info(f"[{self.der}]: {len(named)} served a Link rarity name")

    # ———— Riftbound ———————————————————————————————————————————————————————————
    

async def main() -> None:
    setup_logging()
    config = ScrydexConfig(db_path="scrydex.db")
    async with DERFinder(config) as client:
        await client.der_017()
        

if __name__ == "__main__":
    asyncio.run(main())
        
    
