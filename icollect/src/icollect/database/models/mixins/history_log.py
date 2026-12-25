from __future__ import annotations

from sqlalchemy import Integer
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)


__all__ = (
    "HistoryLog",
)


class HistoryLog:
    """
    Mixin stating the shape shared by every append-only history log.

    A log records that something *happened*. That single fact decides
    everything below, and the point of gathering it here is that a new log
    cannot accidentally be written to a different standard.

    Surrogate key
    -------------
    `id` is an autoincrementing integer, so insertion order is recoverable
    from the key alone. Logs are read from the recent end almost
    exclusively, and ordering by the key is both cheaper and more reliable
    than ordering by a timestamp — two events in the same transaction can
    share a `server_default` timestamp to the microsecond, but never an ID.

    No foreign keys
    ---------------
    A log holds plain ID columns, never `ForeignKey` and never
    `relationship`. The entities an event refers to are free to disappear:
    a copy can be swapped away or hard-deleted, a player can delete and
    purge their account, an expansion can be resynced. The event still
    happened, and the record of it has to survive all of that. A foreign
    key would make the log deletable by cascade — or, worse, make deleting
    a player impossible — and a relationship would invite a join to a row
    that may be gone.

    This is also why no log carries a `TimestampMixin` or a
    `SoftDeleteMixin`: there is no `updated_at` for a row that is never
    updated, and no `deleted_at` for a row that is never deleted. Each log
    declares one timestamp of its own, named for its event —
    `drawn_at`, and whatever the next log's verb turns out to be.

    Attributes
    ----------
    id : `int`
        Autoincrementing primary key. Sequential in event order.
    """

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
