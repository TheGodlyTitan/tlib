from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Never

from .models import GundamCard, GundamExpansion
from scrydex.core import Namespace
from scrydex.lib import TCG

if TYPE_CHECKING:
    from typing import Unpack
    from .params import (
        GundamExpansionParams,
        GundamCardParams,
    )
    from scrydex.query import SearchResults


__all__ = (
    "GundamNamespace",
)


class GundamNamespace(
    Namespace[GundamCard, GundamExpansion, Never]
):
    """Gundam Card Game's surface: its cards and its expansions.

    Every call is `Namespace`'s, which is where they are documented.
    What is declared here is which game this is and which models
    answer for it. Gundam has no sealed products, so `PRODUCT_MODEL`
    stays unset and the product calls raise
    `UnsupportedResourceError`.

    Notes
    -----
    What a sweep of this catalogue costs is recorded in
    ``docs/api-endpoints.md``.
    """

    GAME:            ClassVar[TCG] = TCG.GUNDAM
    CARD_MODEL      = GundamCard
    EXPANSION_MODEL = GundamExpansion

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
            **params: Unpack[GundamCardParams],
        ) -> SearchResults[GundamCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[GundamExpansionParams],
        ) -> SearchResults[GundamExpansion]: ...

