from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Never

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import GundamCard, GundamExpansion

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        GundamCardParams,
        GundamExpansionParams,
    )


__all__ = (
    "GundamNamespace",
)


class GundamNamespace(
    Namespace[GundamCard, GundamExpansion, Never],
):
    """Gundam's cards and expansions."""

    GAME:            ClassVar[TCG]                   = TCG.GUNDAM
    CARD_MODEL:      ClassVar[type[GundamCard]]      = GundamCard
    EXPANSION_MODEL: ClassVar[type[GundamExpansion]] = GundamExpansion

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[GundamCardParams],
        ) -> SearchResults[GundamCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[GundamExpansionParams],
        ) -> SearchResults[GundamExpansion]: ...
