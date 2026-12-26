from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Never

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import RiftboundCard, RiftboundExpansion

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        RiftboundCardParams,
        RiftboundExpansionParams,
    )


__all__ = (
    "RiftboundNamespace",
)


class RiftboundNamespace(
    Namespace[RiftboundCard, RiftboundExpansion, Never],
):
    """Riftbound's cards and expansions."""

    GAME:            ClassVar[TCG]                      = TCG.RIFTBOUND
    CARD_MODEL:      ClassVar[type[RiftboundCard]]      = RiftboundCard
    EXPANSION_MODEL: ClassVar[type[RiftboundExpansion]] = RiftboundExpansion

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[RiftboundCardParams],
        ) -> SearchResults[RiftboundCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[RiftboundExpansionParams],
        ) -> SearchResults[RiftboundExpansion]: ...
