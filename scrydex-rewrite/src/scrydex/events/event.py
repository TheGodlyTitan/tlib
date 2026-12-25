from __future__ import annotations
from typing import ClassVar
from datetime import datetime

from pydantic import ConfigDict, Field

from scrydex.lib import TCG
from scrydex.models import ScrydexModel
from scrydex.utils import utcnow


__all__ = (
    "Event",
)


class Event(ScrydexModel):
    """What every handler receives.

    Attributes
    ----------
    id : `str`
        The delivery's ID. A repeated delivery carries the same one.
    name : `str`
        The API's name for the event, as it arrived.
    tcg : `TCG` | `None`
        The game it is about, or `None` if it is about none.
    received_at : `datetime`
        When this process read the delivery. The API sends no time.
    """

    model_config = ConfigDict(frozen=True)

    HANDLER: ClassVar[str]
    """The handler name that events of this class are for."""

    id:          str
    name:        str
    tcg:         TCG | None = None
    received_at: datetime   = Field(default_factory=utcnow)

    def handlers(self) -> tuple[str, ...]:
        """Return each handler name it is for, the most specific first."""
        return (self.HANDLER, "on_event")
