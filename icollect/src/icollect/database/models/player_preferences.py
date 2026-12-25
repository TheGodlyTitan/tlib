from __future__ import annotations
from typing import TYPE_CHECKING

from zoneinfo import ZoneInfo

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Boolean,
    JSON,
)
from sqlalchemy.orm import (
    mapped_column,
    relationship,
    Mapped,
)

from lib.enums import NotifyTarget

from .declarative import Base
from .mixins import TimestampMixin
from .columns import (
    StringEnum,
    TimezoneType,
)

if TYPE_CHECKING:
    from datetime import datetime
    from .player import Player


class PlayerPreferences(
    Base,
    TimestampMixin,
):
    """
    Every preference one player has changed away from its default.

    One row per player, keyed on `player_id`. A player who has never
    opened the settings menu has no row at all and reads the default
    for every setting.

    Every column is nullable and NULL means unset. A default lives in
    `SETTINGS` beside the member, so retuning one applies immediately
    to every player who never touched it, which is what a game still
    being balanced needs. A column carrying a database default would
    write a concrete value for every player and freeze each default at
    row-creation time, so there is none. A player who did choose has a
    value, and the value wins over the retuned default.

    A setting earns a column on the day something reads it and config
    lists it; until then it lives in `extras`. A column per setting
    regardless would put a dead column on this table for every setting
    that governs a feature nobody has built, and a migration in front
    of every speculative one, which is what `extras` exists to avoid.
    That objection stops holding once a setting has a live consumer:
    then the type is worth enforcing on every write, the value is
    worth querying across players, and the column is worth its
    migration. The boundary is the same bar `config/api/settings.yml`
    already applies to visibility.

    Attributes
    ----------
    player_id : `int`
        The ID of the player these preferences belong to. Primary key.
    account_timezone : `ZoneInfo` | `None`
        The zone this player's days and clock are measured in.
    level_up_messages : `NotifyTarget` | `None`
        Where to tell this player they levelled up.
    draw_images : `bool` | `None`
        Whether a draw's result carries the card's artwork.
    draw_broadcast : `bool` | `None`
        Whether this player's rarest pulls are announced to the server.
    draw_reveals : `bool` | `None`
        Whether a rare pull arrives face down behind the card back.
    confirm_discards : `bool` | `None`
        Whether this player is asked to confirm before a drawn card is
        thrown away.
    accept_payments : `bool` | `None`
        Whether another player may send this player currency.
    payment_receipts : `bool` | `None`
        Whether to DM this player a receipt when another player pays
        them.
    public_profile : `bool` | `None`
        Whether another player may open this player's profile.
    public_views : `bool` | `None`
        Whether a view of this player's profile is counted.
    public_wishlist : `bool` | `None`
        Whether another player may read this player's wishlist.
    public_binder : `bool` | `None`
        Whether another player may browse this player's binder.
    achievement_notifications : `NotifyTarget` | `None`
        Where to tell this player they earned an achievement.
    confirm_grading : `bool` | `None`
        Whether this player is asked to confirm a grading submission.
    grading_notifications : `bool` | `None`
        Whether to DM this player when a card comes back from the
        grader.
    extras : `dict[str, str]`
        Every setting with no column of its own that this player has
        changed, keyed by the member's slug and holding the text
        `SettingSpec.encode` produces. An absent key and a NULL column
        mean the same thing. Never None: a player who has changed none
        of them holds an empty object. A key naming a retired member
        is skipped on read rather than failing it.
    changed_at : `datetime`
        When the player last changed any of them.

    Relationships
    -------------
    `player` - The owning player; deleted with them by cascade
    """

    __tablename__ = "player_settings"

    # ── Ownership ─────────────────────────────────────────────────────────────

    player_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("players.id", ondelete="CASCADE"),
        primary_key=True,
    )

    player: Mapped[Player] = relationship(
        "Player",
        back_populates="settings",
    )

    # ── Promoted ──────────────────────────────────────────────────────────────

    # One column per setting something reads, named for the setting's
    # own slug. `SettingRepository` derives its routing from these
    # names, so a column that is not named for its member is a column
    # the repository cannot find.

    account_timezone: Mapped[ZoneInfo | None] = mapped_column(
        TimezoneType,
        nullable=True,
    )

    level_up_messages: Mapped[NotifyTarget | None] = mapped_column(
        StringEnum(NotifyTarget),
        nullable=True,
    )

    draw_images: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    draw_broadcast: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    draw_reveals: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    confirm_discards: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    accept_payments: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    payment_receipts: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    public_profile: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    public_views: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    public_wishlist: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    public_binder: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    achievement_notifications: Mapped[NotifyTarget | None] = mapped_column(
        StringEnum(NotifyTarget),
        nullable=True,
    )

    confirm_grading: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    grading_notifications: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    # ── Experimental ──────────────────────────────────────────────────────────

    extras: Mapped[dict[str, str]] = mapped_column(
        JSON,
        nullable = False,
        default  = dict,
    )

    # ── Aliases ───────────────────────────────────────────────────────────────

    @property
    def changed_at(self) -> datetime:
        """Alias for updated_at: when this was last changed."""
        return self.updated_at
