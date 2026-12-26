"""The six games, and what a fake API serves for each."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import dataclass

from scrydex import (
    GundamClient,
    LorcanaClient,
    MTGClient,
    OnePieceClient,
    PokemonClient,
    RiftboundClient,
)
from scrydex.gundam import (
    GundamCard,
    GundamCardParams,
    GundamExpansion,
    GundamExpansionParams,
    GundamNamespace,
)
from scrydex.lorcana import (
    LorcanaCard,
    LorcanaCardParams,
    LorcanaExpansion,
    LorcanaExpansionParams,
    LorcanaNamespace,
)
from scrydex.mtg import (
    MTGCard,
    MTGCardParams,
    MTGExpansion,
    MTGExpansionParams,
    MTGNamespace,
)
from scrydex.one_piece import (
    OnePieceCard,
    OnePieceCardParams,
    OnePieceExpansion,
    OnePieceExpansionParams,
    OnePieceNamespace,
    OnePieceProduct,
    OnePieceProductParams,
)
from scrydex.pokemon import (
    PokemonCard,
    PokemonCardParams,
    PokemonExpansion,
    PokemonExpansionParams,
    PokemonNamespace,
    PokemonProduct,
    PokemonProductParams,
)
from scrydex.riftbound import (
    RiftboundCard,
    RiftboundCardParams,
    RiftboundExpansion,
    RiftboundExpansionParams,
    RiftboundNamespace,
)

from .cases import with_includes
from .payloads import payload

if TYPE_CHECKING:
    from scrydex.clients import GameClient


__all__ = (
    "GAMES",
    "Game",
    "PRODUCT_GAMES",
)


@dataclass(frozen=True)
class Game:
    """One game as a caller sees it.

    The segment and the attribute are written out, so that a wrong one in the
    SDK cannot agree with itself.

    Attributes
    ----------
    attribute : `str`
        What a multi-game client calls the game, and its table prefix.
    segment : `str`
        The game's part of an API path.
    product : `str` | `None`
        The recorded sealed product, or `None` if the game serves none.
    """

    attribute:        str
    segment:          str
    client:           type[GameClient]
    namespace:        type
    card_model:       type
    expansion_model:  type
    card_params:      type
    expansion_params: type
    recorded:         str
    product:          str | None  = None
    product_model:    type | None = None
    product_params:   type | None = None

    @property
    def base(self) -> str:
        """The path every request of the game starts with."""
        return f"/{self.segment}/v1"

    @property
    def card(self) -> dict[str, Any]:
        """The recorded card, with prices and population reports."""
        return with_includes(payload(self.recorded))

    @property
    def expansion(self) -> dict[str, Any]:
        """The expansion the recorded card carries."""
        return self.card["expansion"]

    @property
    def sealed(self) -> dict[str, Any]:
        """The recorded product, moved into the card's expansion."""
        assert self.product is not None
        return {**payload(self.product), "expansion": self.expansion}

    def served(self) -> dict[str, Any]:
        """Return what a `FakeAPI` serves for the game."""
        card, expansion = self.card, self.expansion
        served = {
            f"{self.base}/cards":                                  [card],
            f"{self.base}/cards/{card["id"]}":                     card,
            f"{self.base}/expansions":                             [expansion],
            f"{self.base}/expansions/{expansion["id"]}":           expansion,
            f"{self.base}/expansions/{expansion["id"]}/cards":     [card],
        }
        if self.product is not None:
            sealed = self.sealed
            served |= {
                f"{self.base}/sealed":                             [sealed],
                f"{self.base}/sealed/{sealed["id"]}":              sealed,
                f"{self.base}/expansions/{expansion["id"]}/sealed": [sealed],
            }
        return served


GAMES = (
    Game(
        "pokemon", "pokemon", PokemonClient, PokemonNamespace,
        PokemonCard, PokemonExpansion,
        PokemonCardParams, PokemonExpansionParams, "card",
        "product", PokemonProduct, PokemonProductParams,
    ),
    Game(
        "mtg", "magicthegathering", MTGClient, MTGNamespace,
        MTGCard, MTGExpansion,
        MTGCardParams, MTGExpansionParams, "mtg/card",
    ),
    Game(
        "lorcana", "lorcana", LorcanaClient, LorcanaNamespace,
        LorcanaCard, LorcanaExpansion,
        LorcanaCardParams, LorcanaExpansionParams, "lorcana/card",
    ),
    Game(
        "one_piece", "onepiece", OnePieceClient, OnePieceNamespace,
        OnePieceCard, OnePieceExpansion,
        OnePieceCardParams, OnePieceExpansionParams, "one_piece/card",
        "one_piece/product", OnePieceProduct, OnePieceProductParams,
    ),
    Game(
        "gundam", "gundam", GundamClient, GundamNamespace,
        GundamCard, GundamExpansion,
        GundamCardParams, GundamExpansionParams, "gundam/card",
    ),
    Game(
        "riftbound", "riftbound", RiftboundClient, RiftboundNamespace,
        RiftboundCard, RiftboundExpansion,
        RiftboundCardParams, RiftboundExpansionParams, "riftbound/card",
    ),
)

PRODUCT_GAMES = tuple(game for game in GAMES if game.product is not None)
