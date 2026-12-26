from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar, Never

from scrydex.lib import TCG
from scrydex.resources import Namespace

from .models import LorcanaCard, LorcanaExpansion

if TYPE_CHECKING:
    from typing import Unpack
    from scrydex.query import SearchResults
    from .params import (
        LorcanaCardParams,
        LorcanaExpansionParams,
    )


__all__ = (
    "LorcanaNamespace",
)


class LorcanaNamespace(
    Namespace[LorcanaCard, LorcanaExpansion, Never],
):
    """Lorcana's cards and expansions."""

    GAME:            ClassVar[TCG]                    = TCG.LORCANA
    CARD_MODEL:      ClassVar[type[LorcanaCard]]      = LorcanaCard
    EXPANSION_MODEL: ClassVar[type[LorcanaExpansion]] = LorcanaExpansion

    # The base cannot type the keywords, since mypy takes no `Unpack` of a
    # type variable, so these stubs name each search's params.
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[LorcanaCardParams],
        ) -> SearchResults[LorcanaCard]: ...

        def search_expansions(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[LorcanaExpansionParams],
        ) -> SearchResults[LorcanaExpansion]: ...
