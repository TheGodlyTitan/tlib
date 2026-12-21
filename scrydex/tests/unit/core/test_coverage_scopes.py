"""The coverage scope strings, pinned.

A coverage row is keyed on the path of the collection it vouches for, so
the string a URL builder returns is stored data: change it and every row
written before the change stops being found. This suite asserts the
exact string for every game, every resource and every language path the
code builds today, as literals rather than as the expression that
produced them.

No client and no store: `Namespace._url` reads only `tcg` and
`api_version`, and the builders above it read only `path`, all of them
class-level. The instances here are therefore bare -- allocated without
`__init__` -- which keeps the pin on the builders and off the wiring
that the upgrade is about to move.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex.core.cards import CardsResource
from scrydex.core.products import ProductsResource
from scrydex.riftbound.namespace import RiftboundNamespace
from scrydex.one_piece.namespace import OnePieceNamespace
from scrydex.lorcana.namespace import LorcanaNamespace
from scrydex.pokemon.namespace import PokemonNamespace
from scrydex.gundam.namespace import GundamNamespace
from scrydex.mtg.namespace import MTGNamespace
from scrydex.lib import TCG, LanguageCode

if TYPE_CHECKING:
    from typing import Any


EXPANSION_ID = "X1"


def _resource(
    namespace_cls: type[Any], resource_cls: type[Any], model_attr: str,
) -> Any:
    """One game's resource, bound to its namespace and nothing else."""
    resource            = object.__new__(resource_cls)
    resource._namespace = object.__new__(namespace_cls)
    resource.model      = getattr(namespace_cls, model_attr)
    return resource


# game, language, the collection scope, the expansion-scoped scope.
# Pokemon is the one game the API serves a language segment for, and the
# segment goes between the version and the rest of the path.
CARD_SCOPES = [
    (
        PokemonNamespace, None,
        "/pokemon/v1/cards",
        "/pokemon/v1/expansions/X1/cards",
    ),
    (
        PokemonNamespace, LanguageCode.ENGLISH,
        "/pokemon/v1/en/cards",
        "/pokemon/v1/en/expansions/X1/cards",
    ),
    (
        PokemonNamespace, LanguageCode.JAPANESE,
        "/pokemon/v1/ja/cards",
        "/pokemon/v1/ja/expansions/X1/cards",
    ),
    (
        LorcanaNamespace, None,
        "/lorcana/v1/cards",
        "/lorcana/v1/expansions/X1/cards",
    ),
    (
        MTGNamespace, None,
        "/magicthegathering/v1/cards",
        "/magicthegathering/v1/expansions/X1/cards",
    ),
    (
        GundamNamespace, None,
        "/gundam/v1/cards",
        "/gundam/v1/expansions/X1/cards",
    ),
    (
        OnePieceNamespace, None,
        "/onepiece/v1/cards",
        "/onepiece/v1/expansions/X1/cards",
    ),
    (
        RiftboundNamespace, None,
        "/riftbound/v1/cards",
        "/riftbound/v1/expansions/X1/cards",
    ),
]

# The two games with sealed products. Nothing passes a language to the
# product builders, so there is no language row to pin here.
PRODUCT_SCOPES = [
    (
        PokemonNamespace,
        "/pokemon/v1/sealed",
        "/pokemon/v1/expansions/X1/sealed",
    ),
    (
        OnePieceNamespace,
        "/onepiece/v1/sealed",
        "/onepiece/v1/expansions/X1/sealed",
    ),
]


@pytest.mark.parametrize(
    "namespace_cls, language, collection, expansion", CARD_SCOPES,
    ids=lambda value: getattr(value, "__name__", None) or str(value),
)
def test_card_scopes_are_the_strings_coverage_rows_are_keyed_on(
    namespace_cls, language, collection, expansion,
):
    """Both card scopes, for one game and one language path."""
    cards   = _resource(namespace_cls, CardsResource, "CARD_MODEL")
    segment = cards._namespace._language_path(language)

    assert cards._url(language=segment) == collection
    assert cards.expansion_url(
        EXPANSION_ID, language=segment,
    ) == expansion


@pytest.mark.parametrize(
    "namespace_cls, collection, expansion", PRODUCT_SCOPES,
    ids=lambda value: getattr(value, "__name__", None) or str(value),
)
def test_product_scopes_are_the_strings_coverage_rows_are_keyed_on(
    namespace_cls, collection, expansion,
):
    """Both sealed scopes, for one of the two games that serve them."""
    products = _resource(namespace_cls, ProductsResource, "PRODUCT_MODEL")

    assert products._url() == collection
    assert products.expansion_url(EXPANSION_ID) == expansion


def test_every_game_and_language_the_sdk_serves_is_pinned_above():
    """A seventh game, or a third Pokemon language, fails here."""
    assert {case[0].GAME for case in CARD_SCOPES} == set(TCG)

    pinned = {
        (case[0], case[1].name if case[1] is not None else None)
        for case in CARD_SCOPES
    }
    served = {
        (namespace_cls, language.name if language is not None else None)
        for namespace_cls, *_ in CARD_SCOPES
        for language in (None, *namespace_cls.LANGUAGES)
    }

    assert pinned == served
