from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from scrydex.fetch import Progress

if TYPE_CHECKING:
    from .source import Source


__all__ = (
    "SearchProgress",
)


@dataclass(slots=True)
class SearchProgress(Progress):
    """What is known of a search so far. The walk fills it in.

    Attributes
    ----------
    source : `Source` | `None`
        What answers, where that was decided after the search was called.
    """

    source: Source | None = None
