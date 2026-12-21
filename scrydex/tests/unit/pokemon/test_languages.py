"""Pokemon's language paths, offline: what a language segment scopes.

Only Pokemon serves a language segment, so this is Pokemon's own: a
Japanese catalogue is a coverage scope of its own and does not satisfy
`max_age` on the unsegmented one, a language the namespace does not serve
is refused before a request, and a namespace with no language path at all
refuses every one of them.

The payloads in ``payloads/`` are real recorded responses, trimmed of their
``{"data": ...}`` envelope. Nothing here reaches the network or needs a key.
"""
from __future__ import annotations
from datetime import timedelta
import asyncio

import pytest

from scrydex.errors import UnsupportedLanguageError
from scrydex.api import request_key
from scrydex.core.cards import CardsResource

from scrydex.pokemon import Language, PokemonNamespace
from scrydex.storage import ScrydexStorage

from support.fakes import FakeHTTP, fake_client
from support.payloads import payload


CARD      = payload("card")
EXPANSION = payload("expansion")
LISTING   = payload("listing")
PRODUCT   = payload("product")


BODIES = {
    f"/pokemon/v1/cards/{CARD["id"]}":           CARD,
    f"/pokemon/v1/expansions/{EXPANSION["id"]}": EXPANSION,
    f"/pokemon/v1/sealed/{PRODUCT["id"]}":       PRODUCT,
}


# 101 cards is the smallest set that needs a second page.
EXPANSION_ID         = CARD["expansion"]["id"]
EXPANSION_CARDS_PATH = f"/pokemon/v1/expansions/{EXPANSION_ID}/cards"
EXPANSION_CARDS = [
    {**CARD, "id": f"{EXPANSION_ID}-{n}"} for n in range(1, 102)
]
ALL_CARDS_PATH = "/pokemon/v1/cards"
# The card's own expansion, served on its own path too: a scoped sync
# buys the expansion before it walks the cards.
BODIES[f"/pokemon/v1/expansions/{EXPANSION_ID}"] = CARD["expansion"]


def page_key(path: str, page: int = 1) -> str:
    return request_key(
        path, {"page": page, "page_size": 100, "include": CardsResource.INCLUDE},
    )
# 101 listings is the smallest collection that needs a second page.
CARD_LISTINGS_PATH = f"/pokemon/v1/cards/{CARD["id"]}/listings"
CARD_LISTINGS = [
    {**LISTING, "id": f"6d690f4c-e467-432a-9735-{n:012d}", "card_id": CARD["id"]}
    for n in range(1, 102)
]
# A second card with listings of its own, so a card-scoped refresh has
# something it must leave alone.
CARD_B_ID            = "me2-999"
CARD_B_LISTINGS_PATH = f"/pokemon/v1/cards/{CARD_B_ID}/listings"
CARD_B_LISTINGS = [
    {**LISTING, "id": f"7ae1b0c2-1111-4222-8333-{n:012d}", "card_id": CARD_B_ID}
    for n in range(1, 11)
]
# 101 expansions is the smallest collection that needs a second page.
ALL_EXPANSIONS_PATH = "/pokemon/v1/expansions"
EXPANSIONS          = [{**EXPANSION, "id": f"me{n}"} for n in range(1, 102)]
EXPANSION_IDS       = [expansion["id"] for expansion in EXPANSIONS]
# 101 products is the smallest set that needs a second page.
PRODUCT_EXPANSION_ID    = PRODUCT["expansion"]["id"]
EXPANSION_PRODUCTS_PATH = f"/pokemon/v1/expansions/{PRODUCT_EXPANSION_ID}/sealed"
EXPANSION_PRODUCTS = [
    {**PRODUCT, "id": f"{PRODUCT_EXPANSION_ID}-s{n}"} for n in range(1, 102)
]
# Every product of the namespace: the one expansion's, plus one more from a
# second expansion, so a sweep of the set cannot pass for the catalogue.
ALL_PRODUCTS_PATH = "/pokemon/v1/sealed"
ALL_PRODUCTS = [
    *EXPANSION_PRODUCTS,
    {
        **PRODUCT,
        "id": "zz1-s1",
        "expansion": {**PRODUCT["expansion"], "id": "zz1"},
    },
]
# The fixture catalogue is one expansion, so both collections hold the same
# cards; what differs is the path, and so the coverage scope.
COLLECTIONS = {
    EXPANSION_CARDS_PATH: EXPANSION_CARDS,
    ALL_CARDS_PATH:       EXPANSION_CARDS,
    ALL_EXPANSIONS_PATH:  EXPANSIONS,
    CARD_LISTINGS_PATH:   CARD_LISTINGS,
    CARD_B_LISTINGS_PATH: CARD_B_LISTINGS,
    EXPANSION_PRODUCTS_PATH: EXPANSION_PRODUCTS,
    ALL_PRODUCTS_PATH:       ALL_PRODUCTS,
    # The card fixtures' expansion sells no sealed products, which a
    # scoped `sync_catalog` has to be able to find out rather than
    # trip over.
    f"/pokemon/v1/expansions/{EXPANSION_ID}/sealed": [],
    # The language paths, which serve the same two collections under a
    # segment of their own -- so what a language sync proves is the
    # path it asked for and the coverage scope it wrote, not the
    # records, which are the fixture's either way.
    "/pokemon/v1/en/cards":      EXPANSION_CARDS,
    "/pokemon/v1/en/expansions": EXPANSIONS,
    "/pokemon/v1/ja/cards":      EXPANSION_CARDS,
    "/pokemon/v1/ja/expansions": EXPANSIONS,
}


def _http() -> FakeHTTP:
    """The shared fake, over this file's bodies and collections."""
    return FakeHTTP(BODIES, COLLECTIONS)


@pytest.fixture
def namespace(db_path):
    storage = ScrydexStorage(db_path)
    # The real default TTL, in seconds.
    yield PokemonNamespace(fake_client(storage, _http(), ttl=86400.0))
    asyncio.run(storage.close())


# Languages


async def test_sync_catalog_scoped_to_one_language(namespace):
    http   = namespace._client._http
    result = await namespace.sync_catalog(language=Language.JAPANESE)

    # Expansions first, then the cards, both under the language segment.
    assert http.paths[0] == "/pokemon/v1/ja/expansions"
    assert "/pokemon/v1/ja/cards" in http.paths
    assert not any(
        path in ("/pokemon/v1/cards", "/pokemon/v1/expansions")
        for path in http.paths
    )
    # The products have no confirmed language path, so they are bought
    # whole -- see `Namespace.sync_catalog`.
    assert "/pokemon/v1/sealed" in http.paths

    assert result.expansions == len(EXPANSIONS)
    assert result.cards == len(EXPANSION_CARDS)
    assert result.products == len(ALL_PRODUCTS)


async def test_a_language_is_a_coverage_scope_of_its_own(namespace):
    # A Japanese catalogue is not the catalogue, so the unsegmented
    # collection is still unswept and `max_age` does not skip it.
    await namespace.sync_catalog(language=Language.JAPANESE)
    http = namespace._client._http
    http.paths.clear()

    assert (await namespace.sync_cards(max_age=timedelta(days=1))) == len(
        EXPANSION_CARDS,
    )
    assert "/pokemon/v1/cards" in http.paths

    # The same language again, inside `max_age`, is the free one.
    http.paths.clear()
    assert (await namespace.sync_cards(
        language=Language.JAPANESE, max_age=timedelta(days=1),
    )) == 0
    assert http.paths == []


async def test_a_language_pokemon_does_not_serve_spends_nothing(namespace):
    import scrydex.mtg as mtg

    with pytest.raises(UnsupportedLanguageError) as caught:
        french = mtg.Language.FRENCH
        await namespace.sync_catalog(language=french)

    assert caught.value.language == "French"
    assert caught.value.supported == ("English", "Japanese")
    assert namespace._client._http.paths == []


async def test_a_namespace_with_no_language_path_refuses_every_language(db_path):
    from scrydex.lorcana import LorcanaNamespace

    storage = ScrydexStorage(db_path)
    try:
        lorcana = LorcanaNamespace(fake_client(storage, _http(), ttl=86400.0))
        with pytest.raises(UnsupportedLanguageError) as caught:
            await lorcana.sync_catalog(language=Language.ENGLISH)
        assert caught.value.supported == ()
        assert lorcana._client._http.paths == []
    finally:
        await storage.close()
