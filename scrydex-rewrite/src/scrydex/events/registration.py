from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import dataclass

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine
    from scrydex.lib import TCG
    from .event import Event


__all__ = (
    "EventCallback",
    "Registration",
)


# `...`, because ``on_ready`` takes no argument.
type EventCallback = Callable[..., Coroutine[Any, Any, None]]
"""An event handler: an ``async def`` that returns nothing."""


@dataclass(frozen=True, slots=True)
class Registration:
    """A handler, and which events it is called for.

    Attributes
    ----------
    tcg : `TCG` | `None`
        Only events of this game.
    expansion_ids : `frozenset[str]` | `None`
        Only events naming one of these.
    """

    callback:      EventCallback
    tcg:           TCG | None            = None
    expansion_ids: frozenset[str] | None = None

    def match(self, event: Event) -> Event | None:
        """Return the event to call the handler with, or `None` for no call.

        With an `expansion_ids` filter, the event holds only those that
        matched.
        """
        if self.tcg is not None and event.tcg != self.tcg:
            return None
        if self.expansion_ids is None:
            return event

        named   = getattr(event, "expansion_ids", ())
        matched = [id for id in named if id in self.expansion_ids]
        if not matched:
            return None
        return event.model_copy(update={"expansion_ids": matched})
