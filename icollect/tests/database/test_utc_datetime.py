from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    timedelta,
    timezone,
    datetime,
    UTC,
)

from database.models.columns import UTCDateTime

if TYPE_CHECKING:
    from database.types import AsyncSession
    from .conftest import Make
    from database.models import Player


# The bug these tests stand against: `DateTime(timezone=True)` does not
# survive SQLite. Every timestamp came back naive, and
# `discord.utils.format_dt` reads a naive datetime as local time — so a
# draw made a moment ago rendered on the profile shifted by the
# viewer's UTC offset.


# ── Conversion ────────────────────────────────────────────────────────────────

class TestConversion:
    """The decorator's two halves, without a database."""

    def test_aware_binds_as_naive_utc(self) -> None:
        """An offset value is converted to UTC, then stripped."""
        column = UTCDateTime()
        value  = datetime(2026, 10, 17, 20, tzinfo=timezone(timedelta(hours=-4)))

        assert column.process_bind_param(value, None) == datetime(2026, 10, 18, 0)

    def test_naive_binds_unchanged(self) -> None:
        """A naive value is taken to be UTC already, as old rows are."""
        column = UTCDateTime()
        value  = datetime(2026, 10, 18, 0)

        assert column.process_bind_param(value, None) is value

    def test_result_carries_utc(self) -> None:
        """What the driver returns naive comes back tagged UTC."""
        column = UTCDateTime()
        result = column.process_result_value(datetime(2026, 10, 18, 0), None)

        assert result == datetime(2026, 10, 18, 0, tzinfo=UTC)


# ── Round Trip ────────────────────────────────────────────────────────────────

class TestRoundTrip:
    """What a model's timestamp reads back as."""

    async def test_server_default_reads_back_as_utc(
        self,
        session:     AsyncSession,
        make_player: Make[Player],
    ) -> None:
        """`func.now()` is UTC, and arrives labelled as UTC."""
        player = await make_player()
        await session.refresh(player)

        assert player.created_at.utcoffset() == timedelta(0)
        assert abs(player.created_at - datetime.now(UTC)) < timedelta(minutes=5)
