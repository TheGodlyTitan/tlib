from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import date


__all__ = (
    "DailyError",
    "AlreadyClaimedError",
)


class DailyError(Exception):
    """Base exception for every dailies error."""


class AlreadyClaimedError(DailyError):
    """
    The player has already claimed on the day they are on.

    A racing double press does not raise this: the claim row's primary
    key refuses the second insert instead.

    Attributes
    ----------
    on : `date`
        The day already claimed, for the refusal to name.
    """

    def __init__(self, on: date) -> None:
        self.on = on

        super().__init__(f"The daily reward for {on.isoformat()} is claimed.")
