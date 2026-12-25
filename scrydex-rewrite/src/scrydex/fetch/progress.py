from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime


__all__ = (
    "Progress",
)


@dataclass(slots=True)
class Progress:
    """What is known of a walk so far. The walk fills it in.

    Attributes
    ----------
    total_count : `int` | `None`
        Records the API says match. `None` before the first page.
    as_of : `datetime` | `None`
        When the first page was fetched.
    complete : `bool`
        Whether the walk ended with every record handed out.
    """

    total_count: int | None = None
    as_of:       datetime | None = None
    complete:    bool = False
