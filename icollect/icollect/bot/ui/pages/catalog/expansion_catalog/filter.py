from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from ....types import OptionsFilter

if TYPE_CHECKING:
    from typing import Sequence
    from lib.enums import ExpansionType
    from api.content import Expansion


__all__ = (
    "ExpansionCatalogFilter",
)


@dataclass(frozen=True)
class ExpansionCatalogFilter(OptionsFilter["Expansion"]):
    """
    Active filters for the expansion catalog.

    Attributes
    ----------
    expansion_type : `ExpansionType` | `None`
        Restrict to one type — regular, special, promo or energy. None
        shows every type.
    subsets : `bool` | `None`
        Tri-state on whether an expansion has subsets: True for those that
        do, False for those that do not, None for both.
    """

    expansion_type: ExpansionType | None = None
    subsets:        bool | None = None

    def apply(self, rows: Sequence[Expansion]) -> list[Expansion]:
        """
        Return the expansions this filter admits.

        Parameters
        ----------
        rows : `Sequence[Expansion]`
            The expansions to filter.

        Returns
        -------
        `list[Expansion]`
            The matching expansions.
        """
        result = list(rows)

        if self.expansion_type is not None:
            result = [e for e in result if e.type is self.expansion_type]
        if self.subsets is not None:
            result = [e for e in result if e.has_subsets is self.subsets]

        return result

    @property
    def is_empty(self) -> bool:
        """Whether no filter is active."""
        return self.expansion_type is None and self.subsets is None
