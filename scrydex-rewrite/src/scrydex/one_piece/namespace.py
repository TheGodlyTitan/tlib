from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import OnePieceCard, OnePieceExpansion, OnePieceProduct

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        OnePieceCardParams,
        OnePieceExpansionParams,
        OnePieceProductParams,
    )


__all__ = (
    "OnePieceNamespace",
)


class OnePieceNamespace(
    Namespace[OnePieceCard, OnePieceExpansion, OnePieceProduct],
):
    """One Piece's cards, expansions and sealed products."""

    GAME:            ClassVar[TCG]                     = TCG.ONE_PIECE
    CARD_MODEL:      ClassVar[type[OnePieceCard]]      = OnePieceCard
    EXPANSION_MODEL: ClassVar[type[OnePieceExpansion]] = OnePieceExpansion
    PRODUCT_MODEL:   ClassVar[type[OnePieceProduct]]   = OnePieceProduct

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[OnePieceCardParams],
        ) -> SearchResults[OnePieceCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[OnePieceExpansionParams],
        ) -> SearchResults[OnePieceExpansion]: ...

        def search_products(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[OnePieceProductParams],
        ) -> SearchResults[OnePieceProduct]: ...
