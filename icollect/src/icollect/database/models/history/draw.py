from __future__ import annotations
from datetime import datetime
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    String,
    Float,
    Uuid,
    func,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from ..declarative import Base
from ..columns import UTCDateTime
from ..mixins import HistoryLog


__all__ = (
    "DrawHistory",
)


class DrawHistory(
    Base,
    HistoryLog,
):
    """
    Immutable log of every card draw.

    Written once at draw time and never updated. Every column is a plain
    value — see `HistoryLog` for why a log holds no foreign keys and no
    relationships. The consequence worth stating at this level: a row here
    outlives the copy it produced, the pool it was drawn from, and the
    player who drew it.

    `card_id` is denormalised alongside `print_id` rather than resolved
    through it. A print belongs to exactly one card and that never changes,
    so the pair cannot drift — and the draw system's recency windows read
    one or the other on every draw, which would otherwise mean a join to
    `prints` on the hot path for a value already known at write time.

    Attributes
    ----------
    id : `int`
        Autoincrementing primary key, from `HistoryLog`.
    player_id : `int`
        Who drew. Survives that player's deletion and purge.
    print_id : `PrintID`
        The print that was drawn.
    card_id : `CardID`
        The card that print belongs to.
    copy_id : `uuid.UUID`
        The copy this draw created. Survives that copy's deletion.
    pool_id : `str`
        The draw pool the print came from.
    odds : `float` | `None`
        The print's odds in that pool at roll time. None for rows written
        before the column existed.
    was_pity : `bool` | `None`
        Whether the pity pool produced this draw. None for rows written
        before the column existed.
    drawn_at : `datetime`
        When the draw happened. Timezone-aware.

    Why odds and pity are recorded
    ------------------------------
    Both are known only at roll time and are not recoverable afterwards. A
    print's odds depend on the pool's filters and the catalog as it stood
    then, so a pool rebuild or a catalog sync silently changes what the
    same print would roll at today — reading current odds back to describe
    a past draw would be wrong, not merely approximate. Pity is worse: it
    is a property of the player's streak at that instant, and the counter
    it was derived from has already been reset.

    Both are nullable rather than defaulted because the honest value for a
    row written before the columns existed is "unknown", and a stored
    `False` for `was_pity` would be a claim the log cannot support.
    """

    __tablename__ = "draw_history"

    # ── Event ─────────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
    )

    print_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    card_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    copy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    pool_id: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    # ── Roll ──────────────────────────────────────────────────────────────────

    odds: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    was_pity: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    # ── Timestamps ────────────────────────────────────────────────────────────

    drawn_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        nullable=False,
        server_default=func.now(),
    )
