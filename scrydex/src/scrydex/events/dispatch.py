"""Who gets told what: the handler registry and the dispatch order.

A handler is named rather than registered against a class, because the
name is what the user writes and the only thing both ways of declaring
one have in common: a method on a subclass and a function under
``@client.event`` reach here identically. `EVENT_NAMES` is the whole
vocabulary, and a name outside it is refused at registration.

Nothing here touches the network, the database or the client. It takes
an `Event` and calls what asked for it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import inspect
import difflib
import logging

from .models import (
    PAYLOAD_FREE_EVENTS,
    EVENT_NAMES,
    Event,
)

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        Coroutine,
        Callable,
        Iterable,
    )
    from scrydex.lib import TCG

    # `...` rather than `[Event]`: `on_ready` takes no argument, so the
    # one registry holds callbacks of two shapes. `add` is what proves
    # each one is the shape its event name calls for.
    EventCallback = Callable[..., Coroutine[Any, Any, None]]


__all__ = (
    "EventDispatcher",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Registration:
    """One registered callback and the filters that decide when it runs.

    Attributes
    ----------
    callback : `EventCallback`
        The coroutine function to call.
    tcg : `TCG` | `None`
        Only match events for this game. `None` matches every
        game's.
    expansion_ids : `frozenset[str]` | `None`
        Only match events naming at least one of these expansions.
        `None` matches every expansion's.
    """

    callback: EventCallback
    tcg: TCG | None
    expansion_ids: frozenset[str] | None

    def match(self, event: Event) -> Event | None:
        """Return the event this handler should be called with, or `None`
        to skip it.

        Not a predicate, because a filter does not only decide: an
        `expansion_ids` filter also narrows what the handler sees, so a
        handler watching one expansion is never handed a list of forty.

        Parameters
        ----------
        event : `Event`
            The event being dispatched.

        Returns
        -------
        `Event` | `None`
            A copy of the event carrying only the matching expansions,
            or `None` where a filter excludes it. The original is frozen
            and reaches every other handler intact.
        """
        if self.tcg is not None and event.tcg != self.tcg:
            # An event belonging to no game never matches a game
            # filter either, which `!=` already gives.
            return None

        if self.expansion_ids is None:
            return event

        # An event with no expansions cannot satisfy a filter about
        # expansions. Asked by attribute rather than by class so that an
        # event shape added later needs nothing here.
        held = getattr(event, "expansion_ids", None)
        if held is None:
            return None

        matched = [id for id in held if id in self.expansion_ids]
        if not matched:
            return None

        return event.model_copy(update={"expansion_ids": matched})


class EventDispatcher:
    """Every handler a client knows, and the order they are called in.

    Several handlers may share one name. Registering a second does not
    replace the first, and they run in the order they were registered.

    Parameters
    ----------
    tcg : `TCG` | `None`
        The one game this dispatcher serves, which makes a ``tcg=``
        filter a `ValueError`. `None` serves every game.
    """

    def __init__(self, tcg: TCG | None = None) -> None:
        self._tcg = tcg
        self._handlers: dict[str, list[Registration]] = {}

    def __len__(self) -> int:
        """Return the number of callbacks registered across all names."""
        return sum(len(handlers) for handlers in self._handlers.values())

    # Registration

    def add(
        self,
        name:     str,
        callback: EventCallback,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> None:
        """Register one callback under one event name.

        Parameters
        ----------
        name : `str`
            The event to handle. Must be one of `EVENT_NAMES`.
        callback : `EventCallback`
            The coroutine function to call.
        tcg : `TCG` | `None`
            Only receive events for this game. `None`, the default,
            receives every game's.
        expansion_ids : `str` | `Iterable[str]` | `None`
            Only receive events naming at least one of these expansions,
            and receive them narrowed. `None`, the default, receives
            every expansion's.

        Raises
        ------
        `ValueError`
            If `name` is not a Scrydex event, if `tcg` is given on a
            dispatcher already scoped to one, or if `callback` does not
            take what its event is called with.
        `TypeError`
            If `callback` is not a coroutine function. A plain ``def``
            would be called and never awaited.
        """
        if name not in EVENT_NAMES:
            raise ValueError(unknown_name(name))

        if tcg is not None and self._tcg is not None:
            raise ValueError(
                f"tcg= is not accepted here: this client is already "
                f"scoped to {self._tcg.package}",
            )

        if not inspect.iscoroutinefunction(callback):
            raise TypeError(
                f"{getattr(callback, "__name__", callback)!r} must be an "
                f"async def to handle {name}",
            )

        check_arity(name, callback)

        if isinstance(expansion_ids, str):
            expansion_ids = (expansion_ids,)

        self._handlers.setdefault(name, []).append(
            Registration(
                callback = callback,
                tcg      = tcg,
                expansion_ids = (
                    frozenset(expansion_ids)
                    if expansion_ids is not None else None
                ),
            ),
        )
        LOG.debug("registered a handler for %s", name)

    def collect(self, owner: object) -> None:
        """Register every ``on_*`` method the owner declares as a
        handler.

        This is what makes subclassing work without a decorator. Bound
        methods are read off the instance, so ``self`` arrives the way
        the subclass wrote it.

        Parameters
        ----------
        owner : `object`
            The instance whose methods to read.

        Raises
        ------
        `ValueError`
            If a method begins ``on_`` and names no Scrydex event. Such
            a method would never run and never explain itself.
        """
        for name in dir(type(owner)):
            if not name.startswith("on_"):
                continue
            method = getattr(owner, name, None)
            if not callable(method):
                continue
            if name not in EVENT_NAMES:
                raise ValueError(unknown_name(name))
            self.add(name, method)

    def event(
        self,
        name: str | EventCallback | None = None,
        *,
        tcg:           TCG | None = None,
        expansion_ids: str | Iterable[str] | None = None,
    ) -> EventCallback | Callable[[EventCallback], EventCallback]:
        """Register a handler, as a decorator.

        Works bare -- ``@client.event``, taking the event from the
        function's own name -- or called,
        ``@client.event("on_ready")``, which lets the function be called
        anything and is the form that carries filters.

        Parameters
        ----------
        name : `str` | `EventCallback` | `None`
            The event to handle, or the decorated function when the
            decorator is used bare. `None` takes the event from the
            function's name.
        tcg : `TCG` | `None`
            Only receive events for this game. `None` receives every
            game's.
        expansion_ids : `str` | `Iterable[str]` | `None`
            Only receive events naming at least one of these expansions.
            `None` receives every expansion's.

        Returns
        -------
        `EventCallback` | `Callable[[EventCallback], EventCallback]`
            The function unchanged when used bare, so it stays callable
            on its own, and the decorator that registers one when
            called.
        """
        if callable(name):
            # The bare form: `name` is the decorated function itself.
            self.add(name.__name__, name)
            return name

        def decorator(callback: EventCallback) -> EventCallback:
            """Register `callback` for the event and return it unchanged."""
            self.add(
                name or callback.__name__,
                callback,
                tcg           = tcg,
                expansion_ids = expansion_ids,
            )
            return callback

        return decorator

    # Dispatch

    async def dispatch(self, event: Event) -> None:
        """Call every handler this event feeds, most specific name
        first.

        Sequential rather than gathered, so a handler that writes to the
        database is not racing the next one, and because the order is
        part of the contract: ``on_event`` runs after the specific
        handler for the same event.

        A handler that raises is logged at `ERROR` with the event's ID,
        and the rest still run.

        Parameters
        ----------
        event : `Event`
            The event to dispatch.
        """
        for name in event.handlers():
            for handler in self._handlers.get(name, ()):
                matched = handler.match(event)
                if matched is None:
                    continue
                # `on_ready` is told that it happened, not what happened.
                args = () if name in PAYLOAD_FREE_EVENTS else (matched,)
                try:
                    await handler.callback(*args)
                except Exception:
                    LOG.exception(
                        "handler %r raised on event %s (%s)",
                        getattr(handler.callback, "__name__", "?"),
                        event.id,
                        event.name,
                    )


def check_arity(name: str, callback: EventCallback) -> None:
    """Raise unless the handler takes what its event will be called
    with.

    Checked at registration rather than left to the first delivery, so a
    handler of the wrong shape fails at the line that wrote it.

    Done by binding placeholders rather than counting parameters, so
    ``*args``, defaults and keyword-only parameters are all judged by
    whether the call would work.

    Parameters
    ----------
    name : `str`
        The event the handler is registered under.
    callback : `EventCallback`
        The handler to check.

    Raises
    ------
    `ValueError`
        If the handler cannot be called with what the event supplies.
    """
    expected = 0 if name in PAYLOAD_FREE_EVENTS else 1

    try:
        inspect.signature(callback).bind(*(None,) * expected)
    except TypeError:
        takes = "no argument" if not expected else "one argument: the event"
        raise ValueError(
            f"{getattr(callback, "__name__", callback)!r} cannot handle "
            f"{name}, which takes {takes}",
        ) from None


def unknown_name(name: str) -> str:
    """Return the message for a handler name that is not a Scrydex
    event.

    Names the nearest real one when there is one.

    Parameters
    ----------
    name : `str`
        The name that was refused.

    Returns
    -------
    `str`
        The message, carrying a suggestion where one is close enough.
    """
    close      = difflib.get_close_matches(name, EVENT_NAMES, n=1)
    suggestion = f" Did you mean {close[0]!r}?" if close else ""
    return f"{name!r} is not a Scrydex event.{suggestion}"
