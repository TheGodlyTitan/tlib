from __future__ import annotations
from typing import Any, ClassVar

from .event import Event


__all__ = (
    "UnknownEvent",
)


class UnknownEvent(Event):
    """An event this release has no class for.

    Attributes
    ----------
    data : `dict[str, Any]`
        The payload's ``data``, as it arrived.
    """

    HANDLER: ClassVar[str] = "on_event"

    data: dict[str, Any] = {}

    def handlers(self) -> tuple[str, ...]:
        """Return the one handler name that takes any event."""
        return (self.HANDLER,)
