"""The events Scrydex pushes, and the payload they are parsed from.

A delivery says which expansions changed, never what they changed to. An
event therefore carries identity, a game and a list of expansion IDs,
and buying the new values is a separate decision with a separate price.

The wire models are private and mirror the payload exactly; the event
models are public and are what a handler is typed against. Keeping the
two apart is what lets a field the SDK has not learned yet arrive
without breaking a parse.
"""
from __future__ import annotations
from typing import (
    ClassVar,
    Any,
)
from datetime import datetime
import logging

from pydantic import (
    ConfigDict,
    Field,
)

from scrydex.errors import WebhookError
from scrydex.lib import (
    PriceType,
    TCG,
)
from scrydex.models import ScrydexModel
from scrydex.utils import utcnow


__all__ = (
    "Event",
    "PriceUpdate",
    "PopulationUpdate",
    "UnknownEvent",
    "ReadyEvent",
    "EVENT_NAMES",
    "PAYLOAD_FREE_EVENTS",
    "parse_event",
)


LOG = logging.getLogger(__name__)


class Event(ScrydexModel):
    """Base for everything a handler can receive.

    Frozen, because an event is a record of something that already
    happened: a handler that mutated one would change what every handler
    after it sees. `model_copy` is how the expansion filter narrows one.
    """

    model_config = ConfigDict(frozen=True)

    HANDLER: ClassVar[str]
    """The handler name this event's own class answers to.

    A class constant rather than a lookup table elsewhere, the one thing
    that decides it being the class.
    """

    id: str
    """The delivery's own identifier, which a redelivery repeats.

    Scrydex retries a delivery it gets no 2xx for, so this is what tells
    a retry from a new event.
    """

    name: str
    """The API's own event name, in full, exactly as it arrived."""

    tcg: TCG | None = None
    """The game this event is about, or `None` if it is about none.

    A ``tcg=`` filter never matches an event that belongs to no game.
    """

    received_at: datetime = Field(default_factory=utcnow)
    """When this process read the delivery, not when Scrydex sent it.

    The payload carries no timestamp of its own, and the signature's is
    about replay rather than about the change.
    """

    def handlers(self) -> tuple[str, ...]:
        """Return every handler name this event feeds, most specific
        first.

        This is the dispatch order. Each name runs its handlers once,
        however many names matched.
        """
        return (self.HANDLER, "on_event")


class PriceUpdate(Event):
    """Market prices changed for these expansions.

    One class for both kinds, with `type` telling them apart.
    """

    HANDLER: ClassVar[str] = "on_price_update"

    type: PriceType
    """Which prices moved: raw or graded."""

    expansion_ids: list[str] = []
    """The expansions holding at least one card whose price changed."""

    def handlers(self) -> tuple[str, ...]:
        """Return the handler names a price update feeds, most specific
        first.
        """
        # The kind-specific name first, then the one covering both, then
        # the catch-all: a handler that asked for raw prices hears about
        # them before one that asked for any price at all.
        return (
            f"on_{self.type.value}_price_update",
            "on_price_update",
            "on_event",
        )


class PopulationUpdate(Event):
    """Population report data changed for these expansions."""

    HANDLER: ClassVar[str] = "on_pop_report_update"

    expansion_ids: list[str] = []
    """The expansions holding at least one card whose report changed."""


class UnknownEvent(Event):
    """An event whose name this SDK does not recognise.

    Delivered rather than dropped, and only to ``on_event``: there is no
    specific handler for a name that has no meaning here. The raw `data`
    is kept whole, so a caller can act on an event the SDK has not
    learned yet. The receiver answers 200 all the same.
    """

    HANDLER: ClassVar[str] = "on_event"

    data: dict[str, Any] = {}
    """The payload's ``data`` object, exactly as it arrived."""

    def handlers(self) -> tuple[str, ...]:
        """Return the one handler name an unrecognised event feeds."""
        return ("on_event",)


class ReadyEvent(Event):
    """The client has started: the plan is read and the receiver is
    bound.

    Not a webhook, nothing having been delivered, but dispatched through
    the same machinery. It belongs to no game, so a ``tcg=`` filter
    never matches it.

    Its handler takes no argument, so ``async def on_ready(self)`` is
    the whole signature.
    """

    HANDLER: ClassVar[str] = "on_ready"


EVENT_NAMES = frozenset(
    {
        "on_event",
        "on_ready",
        "on_price_update",
        "on_raw_price_update",
        "on_graded_price_update",
        "on_pop_report_update",
    },
)
"""Every handler name the SDK will dispatch to.

What `BaseClient.event` validates a registration against, and what a
subclass's ``on_*`` methods are checked against when the client is
built.
"""


PAYLOAD_FREE_EVENTS = frozenset({ReadyEvent.HANDLER})
"""The handler names called with no argument at all.

``on_ready`` alone: it announces a moment rather than describing a
change. Read off the class rather than spelled again, and read by both
halves of the dispatcher, the registration rejecting a handler of the
wrong shape where it was written and the dispatch calling it with
nothing.

``on_event`` is not in here even when a `ReadyEvent` is what reaches it:
a catch-all is typed against `Event` and must be told which one.
"""


# Parsing

class WireData(ScrydexModel):
    """The payload's ``data`` object. Extra keys are kept, never
    rejected."""

    model_config = ConfigDict(extra="allow")

    expansion_ids: list[str] = []


class WirePayload(ScrydexModel):
    """A delivery body, mirroring the documented payload exactly."""

    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    data: WireData = WireData()


API_EVENTS: dict[str, tuple[Any, dict[str, Any]]] = {
    "expansions.prices.raw_updated":    (PriceUpdate, {"type": PriceType.RAW}),
    "expansions.prices.graded_updated": (
        PriceUpdate,
        {"type": PriceType.GRADED},
    ),
    "expansions.pop_reports.updated":   (PopulationUpdate, {}),
}
"""The API's event names, less their leading game slug, mapped to a
class.

Matched whole rather than split on the last segment, because the last
segment is ambiguous: a pop report delivery ends ``updated`` and a price
delivery ends ``raw_updated``. A name not in here is an `UnknownEvent`.
"""


def parse_event(body: bytes) -> Event:
    """Return the event a delivery body describes.

    Parameters
    ----------
    body : `bytes`
        The raw request body, as it arrived. Raw and not re-serialised:
        the same bytes the signature was computed over.

    Returns
    -------
    `Event`
        A `PriceUpdate`, a `PopulationUpdate`, or an `UnknownEvent` for
        a name this SDK does not know. An unrecognised name is logged at
        `WARNING` and still returned.

    Raises
    ------
    `WebhookError`
        If the body is not JSON, or is JSON carrying no ``id`` and
        ``name``. The receiver turns this into a 400.
    """
    try:
        payload = WirePayload.model_validate_json(body)
    except ValueError as error:
        # The body is attacker-controlled, so what it held stays out of
        # the message and out of the log. What failed is the useful half.
        raise WebhookError(
            "delivery body is not a valid Scrydex event payload",
        ) from error

    slug, _, rest = payload.name.partition(".")
    try:
        tcg = TCG(slug)
    except ValueError:
        LOG.warning("%r names no game this SDK knows", payload.name)
        tcg = None

    entry = API_EVENTS.get(rest)
    if entry is None:
        LOG.warning("%r is not a known Scrydex event", payload.name)
        return UnknownEvent(
            id   = payload.id,
            name = payload.name,
            tcg  = tcg,
            data = payload.data.model_dump(),
        )

    event_cls, extra = entry
    expansion_ids    = payload.data.expansion_ids
    return event_cls(
        id            = payload.id,
        name          = payload.name,
        tcg           = tcg,
        expansion_ids = expansion_ids,
        **extra,
    )
