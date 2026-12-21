from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import (
    Mapped, 
    mapped_column
)

from ..columns import UTCDateTime


class SoftDeleteMixin:
    """
    Mixin that adds soft-delete support to a model.

    When ``deleted_at`` is ``None`` the row is considered active.
    When set, the row is considered soft-deleted and should be
    excluded from normal queries. Use ``is_deleted`` to check
    the current state.

    Attributes
    ----------
    deleted_at : `datetime` | `None`
        The timestamp at which this row was soft-deleted, or ``None``
        if the row is still active.
    is_deleted : `bool`
        ``True`` if this row has been soft-deleted, ``False`` otherwise.
    """
    
    deleted_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        nullable=True,
        default=None,
    )

    @property
    def is_deleted(self) -> bool:
        """Return ``True`` if this row has been soft-deleted."""
        return self.deleted_at is not None