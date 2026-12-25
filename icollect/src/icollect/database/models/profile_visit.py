from __future__ import annotations
from datetime import date

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Date,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from .declarative import Base


class ProfileVisit(Base):
    """
    One player's most recent look at another player's profile.

    A row says "this visitor last opened this profile on this day", so
    the unique visitors a profile had on a given day are its rows
    carrying that date. Opening the same profile twice in a day rewrites
    the row it already has rather than adding a second one, which is
    what makes the count unique by construction instead of by a
    `DISTINCT` the reader has to remember.

    Why the day replaces the history
    --------------------------------
    Keeping `visited_on` in the primary key would record every day a
    visitor ever called, and the table would then grow by a row per
    viewer per day forever with a pruning task to write. One row per
    pair, overwritten, bounds the table by how many players have ever
    looked at each other and needs no cleanup. The cost is that
    yesterday's figure is gone the moment a visitor returns, so this
    answers "how many today" and no question about a trend.

    Why only the owner has a foreign key
    ------------------------------------
    `player_id` cascades, like every other per-player table: a purged
    account takes the record of who visited it along. `visitor_id` is a
    plain ID with no key at all, because a visitor who later deletes
    their account does not unmake the visit, and a cascade from that
    side would quietly lower a figure somebody else already saw.

    Not a history log either, despite that. `HistoryLog` rows are
    append-only and never updated, and this row is overwritten daily by
    design.

    Attributes
    ----------
    player_id : `int`
        The profile's owner. Composite primary key.
    visitor_id : `int`
        The player who looked. Composite primary key.
    visited_on : `date`
        The day they last looked, in UTC.

    Constraints
    -----------
    `(player_id, visitor_id)` - Primary key; one row per pair
    """

    __tablename__ = "profile_visits"

    # ── Ownership ─────────────────────────────────────────────────────────────

    # CASCADE: the visits a profile received are the profile's, and a
    # purge takes them along, matching every other per-player table.
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # ── Visitor ───────────────────────────────────────────────────────────────

    # No foreign key. See the class docstring: a visit outlives the
    # account that made it.
    visitor_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
    )

    # ── Day ───────────────────────────────────────────────────────────────────

    # Unindexed: the primary key already leads on `player_id`, so a
    # count for one profile seeks its own handful of rows and filters
    # the day out of them.
    visited_on: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
