from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from types import MappingProxyType
from zoneinfo import ZoneInfo
import logging

from sqlalchemy import select

from lib.enums import (
    NotifyTarget,
    Setting,
)

from ...models import PlayerPreferences

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from typing import (
        Mapping,
        Any,
    )
    from sqlalchemy import ColumnExpressionArgument
    from lib.enums import SettingValue
    from lib.types import (
        SettingValues,
        PlayerID,
    )


__all__ = (
    "COLUMN_SETTINGS",
    "SettingRepository",
)


LOG = logging.getLogger(__name__)


# ── Routing ───────────────────────────────────────────────────────────────────

COLUMN_SETTINGS: frozenset[Setting] = frozenset(
    setting for setting in Setting
    if setting.value in PlayerPreferences.__table__.columns
)
"""
Every setting stored in a column of its own.

Read off the model's columns rather than declared, because a column is
named for its setting's slug: the schema is the routing table, so the
two cannot fall out of step. A setting that has earned promotion and
has not had it is absent here rather than wrong, and reads from
`extras` as it always did.
"""

# The same settings in a fixed order, beside the columns holding them,
# so a row read and the unpacking of it cannot disagree.
_PROMOTED: tuple[Setting, ...] = tuple(
    setting for setting in Setting
    if setting in COLUMN_SETTINGS
)

_COLUMNS = tuple(
    getattr(PlayerPreferences, setting.value)
    for setting in _PROMOTED
)

_BY_SLUG: Mapping[str, Setting] = MappingProxyType({
    setting.value: setting
    for setting in Setting
})
"""Every setting by its stored slug, for reading an `extras` key."""


class SettingRepository(
    PlayerStateRepository[PlayerPreferences]
):
    """
    Data access layer for PlayerPreferences models. One row holds
    every setting a player has changed away from its default.

    Keyed on `player_id` alone. A player with no row holds every
    default, and so does a player whose row leaves a setting unset:
    `get_value` answers `Setting.default` for both, and `get_settings`
    fills every member in so a caller can index the result without a
    `.get` and a fallback of its own.

    Nothing here distinguishes "left alone" from "set to the value the
    default happens to be". A player who switches a setting off and
    back on keeps a stored value saying so, which costs nothing and
    means a retuned default never silently moves somebody who made a
    choice.

    A setting sits in a column or in `extras`, and `COLUMN_SETTINGS`
    decides which. A column holds a typed value and reads back as one.
    An `extras` key holds the text `SettingSpec.encode` produces, so
    every read of one decodes through the spec and every write encodes
    through it. No caller above this class can tell the two apart: the
    seven public methods keep their signatures and their answers
    whichever side a setting is on.

    The two halves fail differently, and it is worth knowing which is
    which. A value in `extras` naming no member falls back to the
    default, because retiring a member would otherwise fail the whole
    of that player's settings rather than the one setting. A promoted
    choice column raises `DatabaseDecodeError` instead, so retiring a
    member of one is a migration that rewrites the affected rows.
    `ACCOUNT_TIMEZONE` is the only such column today, and it is read
    in front of every claim and every draw.

    Writing is one upsert, whether it is one setting or several. An
    `extras` write reads the stored object first and assigns a fresh
    one, so two concurrent writes to different experimental settings
    can lose the earlier of them; a column write has no such window.

    Defaults come from `SETTINGS`, beside the enum, read through
    `Setting.default`. Not a column default and not config: the value
    has to be known to answer a read for a player with no row at all,
    which is the common case rather than the exception. A column
    default would also freeze it, which is the property
    `PlayerPreferences` keeps nullable columns to avoid.

    No business logic. Which settings a player may see, whether a
    notification can actually be delivered, and what a toggle means to
    the game all belong to the service and to the extensions that read
    these values.
    """

    MODEL: ClassVar[type[PlayerPreferences]] = PlayerPreferences

    ORDER_BY: ClassVar[tuple[str, ...]] = ("player_id",)

    # ── Decoding ──────────────────────────────────────────────────────────────

    @staticmethod
    def _decode(setting: Setting, stored: str, /) -> SettingValue:
        """
        Read one `extras` value, falling back to the default if it no
        longer decodes.

        A toggle always decodes. A mode does not: retiring a `PlayMode`
        member leaves every player who chose it holding a slug with no
        member behind it, and raising here would fail the whole of that
        player's settings rather than the one key. The default is the
        same answer a player with no value gets, which is the closest
        thing to "this choice is gone".

        Parameters
        ----------
        setting : `Setting`
            The setting the value is for, which is what decides how its
            text is read.
        stored : `str`
            The text held under the setting's slug in `extras`.

        Returns
        -------
        `SettingValue`
            The decoded value, or the setting's default if the text
            names nothing.
        """
        try:
            return setting.spec.decode(stored)
        except ValueError:
            LOG.warning(
                "Setting %s holds unreadable value %r; using its default",
                setting.value,
                stored,
            )
            return setting.default

    # ── Internals ─────────────────────────────────────────────────────────────

    async def _read[T](
        self,
        player_id: PlayerID,
        column:    ColumnExpressionArgument[T],
        /,
    ) -> T | None:
        """
        Read one column of a player's row.

        Reads the column rather than the row, so nothing enters the
        session's identity map.

        Returns
        -------
        `T` | `None`
            The column's value, or None if the player has no row. A
            nullable column reads as None either way, which is the
            same statement about the world.
        """
        result = await self.session.execute(
            select(column)
            .where(PlayerPreferences.player_id == player_id),
        )
        return result.scalar_one_or_none()

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_value(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> SettingValue:
        """
        Return one setting resolved for a player.

        One lookup on the player's primary key, and the default when
        they have made no choice.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read. An ID with no account is not an
            error; it holds every default, same as a player who
            has changed nothing.
        setting : `Setting`
            The setting to read.

        Returns
        -------
        `SettingValue`
            The player's choice, or the setting's default if they have
            not made one.
        """
        if setting in COLUMN_SETTINGS:
            column = getattr(PlayerPreferences, setting.value)
            value  = await self._read(player_id, column)

            if value is None:
                return setting.default

            return value

        extras = await self._read(player_id, PlayerPreferences.extras)
        stored = (extras or {}).get(setting.value)

        if stored is None:
            return setting.default

        return self._decode(setting, stored)

    async def is_enabled(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> bool:
        """
        Return whether one toggle is on for a player.

        The read every consuming extension wants, and the reason they
        do not each have to know where the value is kept.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read.
        setting : `Setting`
            The toggle to read.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have not
            made one.

        Raises
        ------
        ValueError
            If the setting is not a toggle. A mode read as a boolean
            would be truthy whichever mode it was, so answering at all
            would be worse than refusing.
        """
        if not setting.spec.is_toggle:
            raise ValueError(
                f"{setting.value} is not a toggle; use get_value",
            )

        value = await self.get_value(player_id, setting)
        return bool(value)

    async def get_timezone(self, player_id: PlayerID, /) -> ZoneInfo:
        """
        Return the zone one player's days and clock are measured in.

        The typed read of `ACCOUNT_TIMEZONE`, in the shape `is_enabled`
        established and for the same reason: the consumers should not
        each repeat the narrowing from `SettingValue` back to the
        member.

        Four callers want it (the daily claim day, the first-draw-of-
        day bonus, the day streak, and the clock a time window is
        judged against), which is three more than justified leaving
        it spelled out at the call site.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read. An ID with no account reads the
            default, as it does for every other setting.

        Returns
        -------
        `ZoneInfo`
            Their zone, never None.

        Raises
        ------
        `DatabaseDecodeError`
            If the stored zone names no member, which a retired
            `TimeZone` member leaves behind until a migration rewrites
            the rows that chose it.
        ValueError
            If `ACCOUNT_TIMEZONE` ever stops taking a `ZoneInfo`,
            which would be a bug in `SETTINGS` rather than in a row.
        """
        value = await self.get_value(player_id, Setting.ACCOUNT_TIMEZONE)

        return value

    async def get_notify_target(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> NotifyTarget:
        """
        Return where one kind of message should reach a player.

        The typed read of a notification setting, in the shape
        `get_timezone` established and for the same reason: the cog
        that picks a destination should not repeat the narrowing from
        `SettingValue` back to the member.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read. An ID with no account reads the
            default, as it does for every other setting.
        setting : `Setting`
            The notification setting to read.

        Returns
        -------
        `NotifyTarget`
            Their choice, never None.

        Raises
        ------
        `DatabaseDecodeError`
            If the stored target names no member, which a retired
            `NotifyTarget` member leaves behind until a migration
            rewrites the rows that chose it.
        ValueError
            If the setting does not take a `NotifyTarget`, which is a
            caller passing the wrong member rather than a bad row.
        """
        value = await self.get_value(player_id, setting)

        return NotifyTarget(value)

    async def get_settings(self, player_id: PlayerID, /) -> SettingValues:
        """
        Return every setting resolved for a player.

        One query, then the defaults filled in. Every member of
        `Setting` is present whether the player has chosen it or not,
        so the caller indexes directly.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read.

        Returns
        -------
        `SettingValues`
            Every setting mapped to its effective value. Never empty
            and never partial.
        """
        overrides = await self.get_overrides(player_id)
        return {
            setting: overrides.get(setting, setting.default)
            for setting in Setting
        }

    async def get_overrides(self, player_id: PlayerID, /) -> SettingValues:
        """
        Return only the settings a player has actually changed.

        What the row says, with no defaults filled in: the answer to
        "what has this player customised", for admin tooling and for
        `get_settings` to build on. A column holding NULL and an
        `extras` key that is absent are both left out, so the two
        resolve identically.

        An `extras` key naming no member is skipped, which is what
        makes retiring an experimental setting cost nothing.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read.

        Returns
        -------
        `SettingValues`
            One entry per setting the player has chosen, or an empty
            mapping if they have chosen none.
        """
        result = await self.session.execute(
            select(*_COLUMNS, PlayerPreferences.extras)
            .where(PlayerPreferences.player_id == player_id),
        )
        row = result.one_or_none()

        if row is None:
            return {}

        *columns, extras = row
        overrides: SettingValues = {}

        for setting, value in zip(_PROMOTED, columns):
            if value is not None:
                overrides[setting] = value

        for slug, stored in extras.items():
            setting = _BY_SLUG.get(slug)
            if setting is not None:
                overrides[setting] = self._decode(setting, stored)

        return overrides

    # ── Write ─────────────────────────────────────────────────────────────────

    async def set_setting(
        self,
        player_id: PlayerID,
        setting:   Setting,
        value:     SettingValue,
    ) -> None:
        """
        Record a player's choice for one setting.

        Writes the value whether or not it matches the default, so a
        choice survives the default being retuned later.

        Unflushed and on the caller's transaction, like every other
        write here.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write. Must be a registered player; the
            foreign key rejects an ID with no account.
        setting : `Setting`
            The setting to write.
        value : `SettingValue`
            The player's choice, of whatever type the setting takes.

        Raises
        ------
        ValueError
            If the value is not of the setting's own type. A mode
            written to a toggle would encode to a slug and read back
            as off, which is a corruption rather than a wrong answer.
        """
        await self.set_settings(player_id, {setting: value})

    async def set_settings(
        self,
        player_id: PlayerID,
        values:    Mapping[Setting, SettingValue],
    ) -> None:
        """
        Record a player's choices for several settings at once.

        One upsert on the caller's transaction, however many settings
        it carries. Every value is checked before any of them is
        written, so a rejected entry leaves the row untouched.

        An entry for a setting with no column of its own merges into
        `extras`, which means reading the stored object first and
        assigning a fresh one: a plain `JSON` column does not track an
        in-place change. Two concurrent writes of different
        experimental settings for one player can therefore lose the
        earlier of them.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write.
        values : `Mapping[Setting, SettingValue]`
            Each setting to write, mapped to the player's choice. An
            empty mapping writes nothing.

        Raises
        ------
        ValueError
            If any value is not of its setting's type.
        """
        if not values:
            return

        assignments: dict[str, Any] = {}
        entries:     dict[str, str] = {}

        for setting, value in values.items():
            spec = setting.spec

            if not isinstance(value, spec.kind):
                raise ValueError(
                    f"{setting.value} takes {spec.kind.__name__}, "
                    f"got {type(value).__name__}",
                )

            if setting in COLUMN_SETTINGS:
                assignments[setting.value] = value
            else:
                entries[setting.value] = spec.encode(value)

        if entries:
            stored = await self._read(player_id, PlayerPreferences.extras)
            assignments["extras"] = {**(stored or {}), **entries}

        await self._upsert(
            values      = dict(player_id=int(player_id), **assignments),
            on_conflict = assignments,
            returning   = PlayerPreferences.player_id,
        )
