from __future__ import annotations
from typing import ClassVar

from .event import Event


__all__ = (
    "ReadyEvent",
)


class ReadyEvent(Event):
    """The client has read the plan and is about to listen.

    This comes from the client, not from Scrydex. ``on_ready`` is called
    without it, and ``on_event`` with it.
    """

    HANDLER: ClassVar[str] = "on_ready"
