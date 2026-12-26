from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Never

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import MTGCard, MTGExpansion

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        MTGCardParams,
        MTGExpansionParams,
    )


__all__ = (
    "MTGNamespace",
)


class MTGNamespace(
    Namespace[MTGCard, MTGExpansion, Never],
):
    """Magic: The Gathering's cards and expansions."""

    GAME:            ClassVar[TCG]                = TCG.MTG
    CARD_MODEL:      ClassVar[type[MTGCard]]      = MTGCard
    EXPANSION_MODEL: ClassVar[type[MTGExpansion]] = MTGExpansion

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[MTGCardParams],
        ) -> SearchResults[MTGCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[MTGExpansionParams],
        ) -> SearchResults[MTGExpansion]: ...
