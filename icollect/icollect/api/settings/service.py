from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from database.repositories import SettingRepository

from .types import PlayerSettings

if TYPE_CHECKING:
    from typing import Collection
    from database.types import AsyncSession
    from lib.enums import (
        NotifyTarget,
        SettingValue,
        Setting,
    )
    from lib.types import PlayerID


__all__ = (
    "SettingsService",
)


LOG = logging.getLogger(__name__)


class SettingsService:
    """
    One player's settings, read and written over a session.

    Defaults live beside the enum and rows live in `SettingRepository`.
    The one rule this layer adds is that a player may only change a
    setting their config makes visible; any other change is logged and
    dropped rather than raising.

    Parameters
    ----------
    visible : `Collection[Setting]`
        The settings a change is allowed to touch, as config lists
        them.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        visible: Collection[Setting],
    ) -> None:
        self._settings = SettingRepository(session)
        self._visible  = frozenset(visible)

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> PlayerSettings:
        """Read every setting resolved for one player."""
        values = await self._settings.get_settings(player_id)
        return PlayerSettings(player_id=player_id, values=values)

    async def is_enabled(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> bool:
        """
        Read one toggle for one player.

        What a feature asking whether another player allows something
        calls, rather than `load`: this reads the one column and
        resolves no other setting, so a value another setting cannot
        decode does not reach a reader who never asked for it.

        The visibility rule is not applied. It governs a write, and
        config hiding a setting does not stop the feature that honours
        it from reading what the player chose.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have not
            made one.

        Raises
        ------
        `ValueError`
            If the setting is not a toggle.
        """
        return await self._settings.is_enabled(player_id, setting)

    async def get_notify_target(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> NotifyTarget:
        """
        Read where one kind of message should reach one player.

        The choice counterpart of `is_enabled`, and read the same way:
        one column, with no other setting resolved, so a value another
        setting cannot decode does not reach a reader who never asked
        for it.

        The visibility rule is not applied, for the same reason it is
        not applied there.

        Returns
        -------
        `NotifyTarget`
            Their choice, or the setting's default if they have not
            made one.

        Raises
        ------
        `ValueError`
            If the setting does not take a `NotifyTarget`.
        """
        return await self._settings.get_notify_target(player_id, setting)

    # ── Writes ────────────────────────────────────────────────────────────────

    async def toggle(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> PlayerSettings:
        """
        Flip one toggle and return what the player's settings became.

        The current value is read here rather than taken from the
        caller, so a stale view cannot write the value it showed when
        it opened. A setting that config hides, or that is not a
        toggle, is left unchanged.

        Returns
        -------
        `PlayerSettings`
            Their settings after the write, or as they stand if the
            change was refused.
        """
        if not self._allows(player_id, setting):
            return await self.load(player_id)

        if not setting.spec.is_toggle:
            LOG.warning(
                "Refused to toggle non-toggle setting %s for %s",
                setting.value,
                player_id,
            )
            return await self.load(player_id)

        current = await self._settings.get_value(player_id, setting)
        await self._settings.set_setting(player_id, setting, not current)

        return await self.load(player_id)

    async def set_value(
        self,
        player_id: PlayerID,
        setting:   Setting,
        value:     SettingValue,
    ) -> PlayerSettings:
        """
        Write one chosen value and return what the settings became.

        A setting that config hides, or a value of the wrong type for
        the setting, is left unchanged.

        Returns
        -------
        `PlayerSettings`
            Their settings after the write, or as they stand if the
            change was refused.
        """
        if not self._allows(player_id, setting):
            return await self.load(player_id)

        if not isinstance(value, setting.spec.kind):
            LOG.warning(
                "Refused %r for setting %s for %s: wrong type",
                value,
                setting.value,
                player_id,
            )
            return await self.load(player_id)

        await self._settings.set_setting(player_id, setting, value)

        return await self.load(player_id)

    # ── Authorisation ─────────────────────────────────────────────────────────

    def _allows(self, player_id: PlayerID, setting: Setting, /) -> bool:
        """
        Return whether config lists this setting for some page.

        Logs the refused change when it does not.
        """
        if setting in self._visible:
            return True

        LOG.warning(
            "Refused to change hidden setting %s for %s",
            setting.value,
            player_id,
        )
        return False
