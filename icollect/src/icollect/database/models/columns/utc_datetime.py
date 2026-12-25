from __future__ import annotations
from datetime import (
    datetime,
    UTC,
)

from sqlalchemy.engine import Dialect
from sqlalchemy import (
    TypeDecorator,
    DateTime,
)


class UTCDateTime(TypeDecorator):
    """
    TypeDecorator for timestamps that are always UTC.

    Stores the moment as a naive DateTime, exactly as a plain
    ``DateTime`` column and ``func.now()`` already do, and attaches
    ``UTC`` on the way back out. ``DateTime(timezone=True)`` does not
    survive SQLite: the driver drops the offset on write and returns a
    naive value on read, which anything downstream then reads as local
    time. ``discord.utils.format_dt`` is the one that shows: a naive
    timestamp renders off by the viewer's offset.

    An aware value is converted to UTC before the offset is dropped. A
    naive one is taken to be UTC already, which is what every row
    written before this type holds.
    """

    impl     = DateTime
    cache_ok = True

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value:   datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value:   datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)
