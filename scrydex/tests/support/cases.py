"""Shared game cases with recorded responses and synthetic pages."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from scrydex.core import CardsResource
from scrydex.api import request_key
from scrydex.account import Plan
from scrydex.riftbound import (
    RiftboundNamespace,
    RiftboundExpansion,
    RiftboundCard,
)
from scrydex.one_piece import (
    OnePieceNamespace,
    OnePieceExpansion,
    OnePieceCard,
)
from scrydex.lorcana import (
    LorcanaNamespace,
    LorcanaExpansion,
    LorcanaCard,
)
from scrydex.pokemon import (
    PokemonNamespace,
    PokemonExpansion,
    PokemonCard,
)
from scrydex.gundam import (
    GundamNamespace,
    GundamExpansion,
    GundamCard,
)
from scrydex.mtg import (
    MTGNamespace,
    MTGExpansion,
    MTGCard,
)

from .payloads import payload
from .prices import (
    WALK_GRADED_PRICE,
    WALK_RAW_PRICE,
)
from .fakes import (
    fake_namespace,
    FakeHTTP,
)

if TYPE_CHECKING:
    from typing import Any
    from scrydex.storage import ScrydexStorage
    from scrydex.core import Namespace


__all__ = (
    "CASES",
    "Case",
    "PAGE_SIZE",
    "RECORDS",
    "USAGE",
    "Wired",
    "with_includes",
    "without_includes",
)


# The recorded credit allowance corresponds to the Starter plan.
USAGE = payload("usage")

# One record beyond a full page forces a second request.
PAGE_SIZE = 100
RECORDS   = 101


def without_includes(card: dict[str, Any]) -> dict[str, Any]:
    """Return a card with empty prices and no ``pop_reports`` per variant."""
    return {
        **card,
        "variants": [
            {
                **{k: v for k, v in variant.items() if k != "pop_reports"},
                "prices": [],
            }
            for variant in card["variants"]
        ],
    }


def with_includes(card: dict[str, Any]) -> dict[str, Any]:
    """Return a card with both price types and empty reports per variant."""
    return {
        **card,
        "variants": [
            {
                **variant,
                "pop_reports": [],
                "prices": [WALK_RAW_PRICE, WALK_GRADED_PRICE],
            }
            for variant in card["variants"]
        ],
    }


@dataclass(frozen=True)
class Case:
    """A game namespace, its models and its recorded card.

    Attributes
    ----------
    payload : `str`
        Name of the recorded card relative to the payload directory,
        without the ``.json`` suffix.
    """

    namespace: type[Namespace]
    card_model: type[Any]
    expansion_model: type[Any]
    payload: str


CASES = [
    Case(PokemonNamespace,   PokemonCard,   PokemonExpansion,   "card"),
    Case(MTGNamespace,       MTGCard,       MTGExpansion,       "mtg/card"),
    Case(GundamNamespace,    GundamCard,    GundamExpansion,    "gundam/card"),
    Case(OnePieceNamespace,  OnePieceCard,  OnePieceExpansion,  "one_piece/card"),
    Case(LorcanaNamespace,   LorcanaCard,   LorcanaExpansion,   "lorcana/card"),
    Case(RiftboundNamespace, RiftboundCard, RiftboundExpansion, "riftbound/card"),
]


class Wired:
    """A game namespace backed by the supplied store and recorded responses."""

    def __init__(
        self,
        case:    Case,
        storage: ScrydexStorage,
        plan:    Plan = Plan.GROWTH,
    ) -> None:
        self.case    = case
        self.storage = storage

        card              = payload(case.payload)
        self.card         = card
        self.expansion    = card["expansion"]
        self.card_id      = card["id"]
        self.expansion_id = self.expansion["id"]

        base                      = f"/{case.namespace.GAME.value}/v1"
        self.cards_path           = f"{base}/cards"
        self.card_path            = f"{self.cards_path}/{self.card_id}"
        self.expansions_path      = f"{base}/expansions"
        self.expansion_path       = f"{self.expansions_path}/{self.expansion_id}"
        self.expansion_cards_path = f"{self.expansion_path}/cards"

        self.cards         = [
            {**card, "id": f"{self.expansion_id}-{n}"}
            for n in range(1, RECORDS + 1)
        ]
        self.card_ids      = [record["id"] for record in self.cards]
        self.expansions    = [
            {**self.expansion, "id": f"{self.expansion_id}-{n}"}
            for n in range(1, RECORDS + 1)
        ]
        self.expansion_ids = [record["id"] for record in self.expansions]

        self.http      = FakeHTTP(
            bodies      = {
                self.card_path:      card,
                self.expansion_path: self.expansion,
            },
            collections = {
                self.cards_path:            self.cards,
                self.expansion_cards_path:  self.cards,
                self.expansions_path:       self.expansions,
            },
        )
        self.namespace = fake_namespace(case.namespace, storage, self.http, plan)

    @property
    def card_key(self) -> str:
        """Return the stored card key with all requested fields."""
        return request_key(self.card_path, {"include": CardsResource.INCLUDE})

    def page_key(self, path: str, page: int = 1) -> str:
        """Return the storage key for a page of cards with all fields.

        Parameters
        ----------
        page : `int`
            One-based page number.
        """
        return request_key(
            path,
            {"page": page, "page_size": PAGE_SIZE, "include": CardsResource.INCLUDE},
        )

    @property
    def cards_resource(self) -> Any:
        """Return the card resource bound to this namespace."""
        return self.namespace._cards

    @property
    def expansions_resource(self) -> Any:
        """Return the expansion resource bound to this namespace."""
        return self.namespace._expansions

    @property
    def repository(self) -> Any:
        """Return the repository used by the card resource."""
        return self.namespace._cards._repository

    @property
    def expansion_rows(self) -> Any:
        """Return the repository for this game's expansion model."""
        return self.namespace._expansions._repository

    @property
    def paths(self) -> list[str]:
        """Return the paths in request order, including repeated requests."""
        return self.http.paths
