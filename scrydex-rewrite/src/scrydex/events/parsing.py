from __future__ import annotations
from typing import Any
import logging

from pydantic import ValidationError

from scrydex.errors import WebhookError
from scrydex.lib import PriceType, TCG
from scrydex.models import ScrydexModel

from .event import Event
from .unknown_event import UnknownEvent
from .updates import PopulationUpdate, PriceUpdate


__all__ = (
    "parse_event",
)


LOG = logging.getLogger(__name__)

UPDATES: dict[str, tuple[type[Event], dict[str, Any]]] = {
    "expansions.prices.raw_updated":    (PriceUpdate, {"type": PriceType.RAW}),
    "expansions.prices.graded_updated": (
        PriceUpdate, {"type": PriceType.GRADED},
    ),
    "expansions.pop_reports.updated":   (PopulationUpdate, {}),
}
"""The API's event names after the game, with the class of each and what the
name says about it."""


class Payload(ScrydexModel):
    """A delivery body."""

    id:   str
    name: str
    data: dict[str, Any] = {}


def parse_event(body: bytes) -> Event:
    """Return the event a delivery body describes, without proving it genuine.

    Raises
    ------
    `WebhookError`
        If the body is not an event.
    """
    try:
        payload = Payload.model_validate_json(body)
        return build_event(payload)
    except ValidationError:
        # Whoever sent it chose what it says, so neither the message nor a
        # chained traceback repeats it.
        raise WebhookError(
            "delivery body is not a valid Scrydex event payload",
        ) from None


def build_event(payload: Payload) -> Event:
    """Return the event of the class its name stands for."""
    slug, _, name = payload.name.partition(".")
    tcg = TCG(slug) if slug in TCG else None
    common: dict[str, Any] = {
        "id": payload.id, "name": payload.name, "tcg": tcg,
    }
    if tcg is None:
        LOG.warning("%r names no game this SDK knows", payload.name)

    if name not in UPDATES:
        LOG.warning("%r is not a known Scrydex event", payload.name)
        return UnknownEvent(**common, data=payload.data)

    event, known = UPDATES[name]
    return event.model_validate({
        **common, **known,
        "expansion_ids": payload.data.get("expansion_ids", []),
    })
