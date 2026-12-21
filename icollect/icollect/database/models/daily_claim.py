from __future__ import annotations
from datetime import (
    datetime,
    date,
)

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Integer,
    Date,
    func,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from .declarative import Base
from .columns import UTCDateTime


__all__ = (
    "DailyClaim",
)


class DailyClaim(Base):
    """
    One player's claim of the daily reward, on one UTC day.

    A row says "this player claimed on this day", and the day is half
    the primary key, so a second claim for the same day is refused by
    the table rather than by a check two overlapping sessions can both
    pass. The log is also what a calendar is drawn from: the days
    claimed this month are the rows whose `claimed_on` falls inside
    it, so the month resets because the count does and no job has to
    run.

    Why the streak is written on the row
    ------------------------------------
    The dates already imply the run length, so a reader could walk
    backwards from today until a day is missing. `DayStreakTrigger`
    does exactly that, over a window its own definition bounds at
    seven days. A displayed streak has no such bound, and a player on
    day 400 would cost 400 rows on every page open. One integer on a
    row that is being inserted anyway makes it a single-row read.

    The cost is that the run length is now stated twice, so the column
    and the dates can disagree. The dates stay the record, and a
    drifted column is repairable with one pass over the log. That is
    the trade `PlayerStat` makes against the draw history.

    Why this is not a history log
    -----------------------------
    `HistoryLog` forbids foreign keys and relationships, so that a
    logged event outlives the rows it names. A claim is not such an
    event. It is one player's own state, meaningless without them, and
    a purged account should take its claims along the way it takes its
    balances. So the table keeps the cascade and skips the mixin,
    which is where `GradingSubmission` arrived from the other side.

    No `TimestampMixin` either: a claim row is written once and never
    updated, so `updated_at` could only ever equal `created_at`.
    `claimed_at` is the one timestamp, named for the event.

    Attributes
    ----------
    player_id : `int`
        Whose claim it is. Composite primary key.
    claimed_on : `date`
        The UTC day claimed. Composite primary key.
    streak : `int`
        The run length this claim reached, at least 1.
    claimed_at : `datetime`
        When the claim landed, for the audit. No screen reads it.

    Constraints
    -----------
    `(player_id, claimed_on)` - Primary key; one claim per day
    """

    __tablename__ = "daily_claims"

    # ── Ownership ─────────────────────────────────────────────────────────────

    # CASCADE: a claim is the player's own state and means nothing
    # without them, so a purge takes it, as it does their balances.
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # ── Day ───────────────────────────────────────────────────────────────────

    # Unindexed: the primary key leads on `player_id`, so every read
    # seeks one player's own rows and filters the day out of them.
    claimed_on: Mapped[date] = mapped_column(
        Date,
        primary_key=True,
    )

    # ── Streak ────────────────────────────────────────────────────────────────

    streak: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # ── Timestamps ────────────────────────────────────────────────────────────

    claimed_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default=func.now(),
    )
