from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from .declarative import Base
from .mixins import TimestampMixin


class WishlistEntry(
    Base,
    TimestampMixin,
):
    """
    One print a player is looking for.

    A row is a single wish: this player wants this print. Wanting three
    prints of one card is three rows, and the composite primary key
    makes a duplicate impossible rather than merely unlikely. There is
    no "any print" row, so neither column is nullable.

    No card column, either. A print already names its card, non-null,
    on `PrintRow.card_id`. Storing it again here would be a second
    copy of one fact, free to disagree with the first after a content
    edit; a caller grouping a wishlist by card walks the print instead.

    Why a wish is hard-deleted
    --------------------------
    `CardCopy` carries `SoftDeleteMixin` because a copy is property and
    its provenance has to outlive its removal. A wish is a current
    intention with no history worth keeping, so removing one removes
    the row and `TimestampMixin` is the only mixin here.

    Why the print cascades rather than restricting
    ----------------------------------------------
    `copies.print_id` is RESTRICT, because a print must not vanish out
    from under somebody's property. A wish is not property: if a
    content sync drops a print, a wish for it means nothing and should
    go with it rather than block the sync.

    RESTRICT would also misreport itself. `DeleteRestrictedError` is
    built from `PrintRepository.RESTRICTED_BY`, a single table name
    currently reading `"copies"`, so a wish blocking a print delete
    would raise an error naming copies.

    Attributes
    ----------
    player_id : `int`
        The player who wants the print. Composite primary key.
    print_id : `str`
        The print they want. Composite primary key.

    Constraints
    -----------
    `(player_id, print_id)` - Primary key; one wish per player per print
    """

    __tablename__ = "wishlist_entries"

    # ── Ownership ─────────────────────────────────────────────────────────────

    # CASCADE: a wishlist is exclusively the player's, and a purge takes
    # it along, matching every other per-player table.
    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # ── Print ─────────────────────────────────────────────────────────────────

    # CASCADE rather than the RESTRICT copies use. See the class
    # docstring: a wish is an intention, not property.
    print_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("prints.id", ondelete="CASCADE"),
        primary_key=True,
    )
