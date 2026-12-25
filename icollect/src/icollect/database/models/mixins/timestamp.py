from __future__ import annotations

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import (
    Mapped, 
    mapped_column
)

from ..columns import UTCDateTime


class TimestampMixin:
    """
    Mixin that adds ``created_at`` and ``updated_at`` timestamp columns to a model.

    ``created_at`` is set once on insert and never changes.
    ``updated_at`` is set on insert and refreshed on every update.

    Attributes
    ----------
    created_at : `datetime`
        The timestamp at which this row was first inserted.
    updated_at : `datetime`
        The timestamp at which this row was last updated.
    """

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default = func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default = func.now(),
        onupdate       = func.now(),
    )
