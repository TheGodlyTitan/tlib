from __future__ import annotations
from typing import TYPE_CHECKING
from collections import defaultdict
from typing import (
    Awaitable, 
    Callable, 
)

type EventHandler[Event] = Callable[[TEvent], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe[TEvent](self, event_type: type[TEvent], handler: Handler[TEvent]) -> None:
        self._handlers[event_type].append(handler)

    async def publish[TEvent](self, event: TEvent) -> None:
        for handler in self._handlers[type(event)]:
            await handler(event)