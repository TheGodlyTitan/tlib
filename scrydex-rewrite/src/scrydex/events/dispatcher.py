from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio
import difflib
import inspect
import logging

from .ready_event import ReadyEvent
from .registration import Registration

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from scrydex.lib import TCG
    from .event import Event
    from .registration import EventCallback


__all__ = (
    "EVENT_NAMES",
    "EventDispatcher",
)


LOG = logging.getLogger(__name__)

EVENT_NAMES = frozenset({
    "on_event",
    "on_ready",
    "on_price_update",
    "on_raw_price_update",
    "on_graded_price_update",
    "on_pop_report_update",
})
"""Every name a handler can have."""


class EventDispatcher:
    """The handlers, in the order they were registered.

    Parameters
    ----------
    tcg : `TCG` | `None`
        The one game the client is for. Handlers then take no `tcg` filter.
    """

    def __init__(self, tcg: TCG | None = None) -> None:
        self._tcg = tcg
        self._handlers: dict[str, list[Registration]] = {}

    def __len__(self) -> int:
        """Return how many handlers are registered."""
        return sum(map(len, self._handlers.values()))

    def add(
        self,
        name:     str,
        callback: EventCallback,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> None:
        """Register a handler, after any others of the same name.

        Raises
        ------
        `ValueError`
            If the name is no event, if the handler does not take what the
            event is called with, or if `tcg` is given where the client
            already has one.
        `TypeError`
            If the handler is not an ``async def``.
        """
        check_name(name)
        if tcg is not None and self._tcg is not None:
            raise ValueError(
                f"tcg= is not accepted here: this client is already "
                f"scoped to {self._tcg.package}",
            )
        check_callback(name, callback)
        if isinstance(expansion_ids, str):
            expansion_ids = (expansion_ids,)
        if expansion_ids is not None:
            expansion_ids = frozenset(expansion_ids)
        self._handlers.setdefault(name, []).append(
            Registration(callback, tcg, expansion_ids),
        )
        LOG.debug("registered a handler for %s", name)

    def collect(self, owner: object) -> None:
        """Register every method of `owner` whose name starts with ``on_``.

        Raises
        ------
        `ValueError`
            If one of the names is no event.
        """
        for name in dir(type(owner)):
            if name.startswith("on_"):
                method = getattr(owner, name)
                if callable(method):
                    self.add(name, method)

    def event(
        self,
        name: str | EventCallback | None = None,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> EventCallback | Callable[[EventCallback], EventCallback]:
        """Register a handler, as a decorator with or without arguments."""
        if callable(name):
            self.add(name.__name__, name)
            return name

        def decorator(callback: EventCallback) -> EventCallback:
            """Register `callback`, and return it unchanged."""
            self.add(
                name or callback.__name__,
                callback,
                tcg           = tcg,
                expansion_ids = expansion_ids,
            )
            return callback

        return decorator

    async def dispatch(self, event: Event) -> None:
        """Call each handler the event is for, one after the other.

        One that raises is logged, and the rest still run.
        """
        for name in event.handlers():
            for handler in self._handlers.get(name, ()):
                matched = handler.match(event)
                if matched is None:
                    continue
                args = () if name == ReadyEvent.HANDLER else (matched,)
                try:
                    await handler.callback(*args)
                except (Exception, asyncio.CancelledError) as exc:
                    # Raised by something the handler awaited, unless this
                    # task is itself being cancelled.
                    task = asyncio.current_task()
                    if isinstance(exc, asyncio.CancelledError) and (
                        task is None or task.cancelling()
                    ):
                        raise
                    LOG.exception(
                        "handler %r raised on event %s (%s)",
                        name_of(handler.callback), event.id, event.name,
                    )


def check_name(name: str) -> None:
    """Raise `ValueError` unless a handler can have this name."""
    if name in EVENT_NAMES:
        return
    close      = difflib.get_close_matches(name, EVENT_NAMES, n=1)
    suggestion = f" Did you mean {close[0]!r}?" if close else ""
    raise ValueError(f"{name!r} is not a Scrydex event.{suggestion}")


def check_callback(name: str, callback: EventCallback) -> None:
    """Raise unless a handler can be awaited with what its event passes."""
    if not inspect.iscoroutinefunction(callback):
        raise TypeError(
            f"{name_of(callback)!r} must be an async def to handle {name}",
        )
    ready = name == ReadyEvent.HANDLER
    try:
        inspect.signature(callback).bind(*(() if ready else (None,)))
    except TypeError:
        takes = "no argument" if ready else "one argument: the event"
        raise ValueError(
            f"{name_of(callback)!r} cannot handle {name}, which takes {takes}",
        ) from None


def name_of(callback: EventCallback) -> str:
    """Return a handler's name for a message."""
    return getattr(callback, "__name__", repr(callback))
