from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
    Never,
)

from scrydex.core import Namespace
from scrydex.lib import TCG

from .models import (
    RiftboundExpansion,
    RiftboundCard,
)


if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        RiftboundExpansionParams,
        RiftboundCardParams,
    )



__all__ = (
    "RiftboundNamespace",
)


class RiftboundNamespace(
    Namespace[RiftboundCard, RiftboundExpansion, Never]
):
    """Riftbound's surface: its cards and its expansions.

    Every call is `Namespace`'s, which is where they are documented.
    What is declared here is which game this is and which models
    answer for it. Riftbound has no product model yet, so
    `PRODUCT_MODEL` stays unset and the product calls raise
    `UnsupportedResourceError`.

    Notes
    -----
    What a sweep of this catalogue costs is recorded in
    ``docs/api-endpoints.md``.
    """

    GAME:            ClassVar[TCG] = TCG.RIFTBOUND
    CARD_MODEL      = RiftboundCard
    EXPANSION_MODEL = RiftboundExpansion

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
            **params: Unpack[RiftboundCardParams],
        ) -> SearchResults[RiftboundCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[RiftboundExpansionParams],
        ) -> SearchResults[RiftboundExpansion]: ...
