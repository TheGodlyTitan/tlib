from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from .models import OnePieceCard, OnePieceExpansion, OnePieceProduct
from scrydex.core import Namespace
from scrydex.lib import TCG

if TYPE_CHECKING:
    from typing import Unpack
    from .params import (
        OnePieceExpansionParams,
        OnePieceProductParams,
        OnePieceCardParams,
    )
    from scrydex.query import SearchResults


__all__ = (
    "OnePieceNamespace",
)


class OnePieceNamespace(
    Namespace[OnePieceCard, OnePieceExpansion, OnePieceProduct]
):
    """One Piece's surface: its cards, expansions and sealed products.

    The card, expansion and product calls are `Namespace`'s, which is
    where each is documented. Sealed products are served for this game
    and Pokemon alone, which is why `PRODUCT_MODEL` is declared here
    and not on the other four games.

    Notes
    -----
    What a sweep of this catalogue costs is recorded in
    ``docs/api-endpoints.md``.
    """

    GAME:            ClassVar[TCG] = TCG.ONE_PIECE
    CARD_MODEL      = OnePieceCard
    EXPANSION_MODEL = OnePieceExpansion
    PRODUCT_MODEL   = OnePieceProduct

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

