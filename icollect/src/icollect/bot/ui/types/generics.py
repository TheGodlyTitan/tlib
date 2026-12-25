from __future__ import annotations
from typing import (
    AsyncContextManager,
    Awaitable,
    Callable,
    Protocol,
)

from discord import Interaction


__all__ = (
    "ServiceFactory",
    "LabelledOption",
    "ButtonCallback",
    "ItemCallback",
)


type ButtonCallback = Callable[[Interaction], Awaitable[None]]
"""
What a single-action component hands back: the interaction, and nothing
else. The component carries no payload of its own, so the view it
belongs to supplies whatever context the handler needs by closing over
it.
"""

type ItemCallback[T] = Callable[[Interaction, T], Awaitable[None]]
"""
What a component carrying a payload hands back: the interaction, and
the thing that was picked or pressed.

One alias for every such component rather than a name per payload.
Twelve of those names existed and all spelled the same type: a card, a
page number, a target player, a challenge icon, a holding, an admin
section. What the payload *is* belongs at the use site — written
`ItemCallback[Card]` — not in a second vocabulary of type names
a reader has to learn before they can tell two of them apart.

Components report and never navigate, which is what keeps one reusable
across pages that do different things with the same selection.
"""

type ServiceFactory[S] = Callable[[], AsyncContextManager[S]]
"""
How a view opens a service: it is handed the factory, not the service.

A view outlives the session it would hold. Its timeout is minutes and a
session held across one is a connection kept open while a player reads,
so each action opens its own and closes it again. The view therefore
needs something it can call rather than something already open. The cog
hands it the accessor for the service it wants, and the view writes
`async with self._service() as service`.

Generic for the same reason `ItemCallback` is. Six views take one, and
each spelled the same callable type out privately before this alias
existed. Which service it opens belongs at the use site, written
`ServiceFactory[ContentService]`, not in an alias per service a reader
has to compare to see are the same shape.
"""


class LabelledOption(Protocol):
    """
    A value that can describe its own select option.

    What `LabelledSelect` needs of a row and no more: the text, the
    subtitle, the icon key, and the string that comes back when it is
    picked. A `StrEnum` whose members carry `label`, `summary` and
    `icon` properties satisfies it already, which is how the admin
    panel's three option enums are served by one select.

    Structural rather than a base class, so an enum stays an enum and
    the cog that owns it needs no import from here to qualify.
    """

    @property
    def value(self) -> str: ...

    @property
    def label(self) -> str: ...

    @property
    def summary(self) -> str: ...

    @property
    def icon(self) -> str: ...
