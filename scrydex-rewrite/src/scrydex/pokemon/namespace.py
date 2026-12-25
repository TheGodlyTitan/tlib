from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import PokemonCard, PokemonExpansion

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import PokemonCardParams, PokemonExpansionParams


__all__ = (
    "PokemonNamespace",
)


class PokemonNamespace(Namespace[PokemonCard, PokemonExpansion]):
    """Pokémon's cards and expansions."""

    GAME:            ClassVar[TCG]                    = TCG.POKEMON
    CARD_MODEL:      ClassVar[type[PokemonCard]]      = PokemonCard
    EXPANSION_MODEL: ClassVar[type[PokemonExpansion]] = PokemonExpansion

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
