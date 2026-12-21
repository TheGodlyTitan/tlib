from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from zoneinfo import ZoneInfo

from lib.enums import (
    Setting,
    SettingGroup,
)

from .base import PagedView
from ..pages.settings import SettingsPage
from ..modals import (
    SettingModeModal,
    TimezoneModal,
)

if TYPE_CHECKING:
    import discord
    from discord import Member, User
    from bot.icons import IconRegistry
    from bot.ui.config import UIConfig
    from ..types import (
        ServiceFactory,
        ButtonCallback,
    )
    from lib.enums import SettingChoice
    from api.settings import (
        SettingsService,
        PlayerSettings,
    )
    from api.settings import SettingsAPIConfig


__all__ = (
    "SettingsView",
)


LOG = logging.getLogger(__name__)


class SettingsView(PagedView):
    """
    A player's own settings, one page per feature.

    Sent only to its owner, and only ever ephemerally. There is no
    read-only rendering of somebody else's settings and no target
    anywhere in this extension, which is why no component here checks
    who clicked it.

    General first, then a page per feature
    --------------------------------------
    The menu opens on `GENERAL`, which holds the settings that are no
    one feature's business, and the navigation select below reaches
    each feature's own page. An earlier version had two pages and a
    button per page; a page per feature outgrows that, which is why
    navigation is a select now. See `SettingsPageSelect`.

    Why a change is one interaction
    -------------------------------
    Picking a toggle in the settings select writes it. There is no
    Apply button and no pending state to lose, so what is on screen
    after a redraw is always what the rows say. A toggle is reversible
    by repeating it, which is cheaper than a confirm step on every
    change.

    A setting that is not a toggle cannot work that way, there being no
    inverse of "mobile", so picking one opens `SettingModeModal` and
    the write happens on submit. Dismissing the modal changes nothing.

    One setting at a time
    ---------------------
    The settings select is single-selection. The earlier multi-select
    let a player flip several toggles at once, which stops making
    sense once a page can mix a toggle with a setting that has to open
    a modal: there is no one gesture that finishes both.

    A write defers before it writes
    -------------------------------
    `show_page` answers the interaction for a navigation, but a change
    writes first and renders afterwards, so the two write paths
    acknowledge the interaction themselves. `_load` is not where a
    write belongs: it runs on every render, and a page turn must not
    repeat one.

    Sessions
    --------
    Holds a service *factory* rather than a service, matching
    `WishlistView`: a view lives for three minutes while a player
    reads, and holding a connection open across that is what exhausts
    a pool. Each change opens a session, writes, and closes it again.

    The way out, and the way out of the game
    ----------------------------------------
    Back and Delete Account are the cog's own callbacks, exposed as
    properties for `SettingsPage` to hand to its buttons. Deletion
    lives on this menu rather than behind a command of its own: the
    menu a player opens to change how the game treats them is where
    leaving belongs, and the cog that owns the account lifecycle still
    does the deleting.
    """

    def __init__(
        self,
        service:   ServiceFactory[SettingsService],
        icons:     IconRegistry,
        config:    SettingsAPIConfig,
        values:    PlayerSettings,
        user:      User | Member,
        on_back:   ButtonCallback,
        on_delete: ButtonCallback,
        *,
        ui_config:   UIConfig | None = None,
        group:       SettingGroup    = SettingGroup.GENERAL,
        timeout:     float           = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)

        self._service   = service
        self._icons     = icons
        self._config    = config
        self._values    = values
        self._user      = user
        self._on_back   = on_back
        self._on_delete = on_delete
        self._ui_config = ui_config
        self._group     = group

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> SettingsPage:
        """
        Resolve the page for the group currently being shown.

        Returns
        -------
        `SettingsPage`
            The page to render. Which settings it carries comes from
            config every time, which is what lets a feature's page
            appear the day its settings are listed.
        """
        return SettingsPage(
            view       = self,
            icons      = self._icons,
            config     = self._config,
            values     = self._values,
            user       = self._user,
            group      = self._group,
            ui_config  = self._ui_config,
        )

    # ── The Cog's Controls ────────────────────────────────────────────────────

    @property
    def on_back(self) -> ButtonCallback:
        """Where Back goes, which the cog decided when it opened this."""
        return self._on_back

    @property
    def on_delete(self) -> ButtonCallback:
        """What Delete Account does, likewise."""
        return self._on_delete

    # ── Navigation ────────────────────────────────────────────────────────────

    async def go_page(
        self,
        interaction: discord.Interaction,
        group:       SettingGroup,
    ) -> None:
        """
        Switch to another page, without re-reading the settings.

        The snapshot already holds every member of `Setting`, so
        changing page is a redraw and not a round trip to the
        database.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        group : `SettingGroup`
            The page to show, which may be the one already shown.
        """
        self._group = group
        await self.show_page(interaction)

    # ── Changes ───────────────────────────────────────────────────────────────

    async def change_setting(
        self,
        interaction: discord.Interaction,
        setting:     Setting,
    ) -> None:
        """
        Apply the picked setting, or ask for a value first.

        A toggle is flipped and the page redrawn from what the rows
        say, reloaded through the service rather than inverted on the
        held snapshot, so the page reflects the table even if
        something else wrote to it while this view was open.

        Anything else has no inverse to apply, so the modal collects
        the value and `set_mode` finishes the change.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        setting : `Setting`
            The setting the player picked.
        """
        if setting == Setting.ACCOUNT_TIMEZONE:
            await self._open_timezone_modal(interaction, setting)
            return

        if not setting.spec.is_toggle:
            await self._open_mode_modal(interaction, setting)
            return

        player_id = self._values.player_id
        await self._defer(interaction)

        async with self._service() as service:
            self._values = await service.toggle(player_id, setting)

        LOG.debug(
            "User %s (%s) toggled %s",
            self._user.name,
            player_id,
            setting.value,
        )

        await self.show_page(interaction)

    async def _open_mode_modal(
        self,
        interaction: discord.Interaction,
        setting:     Setting,
    ) -> None:
        """
        Send the modal for a setting that is not a toggle.

        Not deferred, and it cannot be: an interaction that has been
        acknowledged cannot answer with a modal. The current value is
        read off the held snapshot rather than re-queried, because it
        only decides which option opens selected and the write that
        follows reads nothing from it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer, with the modal.
        setting : `Setting`
            The setting to collect a value for.
        """
        current = self._values.value(setting)

        await interaction.response.send_modal(
            SettingModeModal(
                setting,
                current,
                self.set_mode,
            ),
        )

    async def _open_timezone_modal(
        self,
        interaction: discord.Interaction,
        setting:     Setting,
    ) -> None:
        """
        Send the timezone modal for ACCOUNT_TIMEZONE setting.

        Uses UIConfig to provide the 25 suggested timezones.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer, with the modal.
        setting : `Setting`
            The setting to collect a value for.
        """
        current = self._values.value(setting)

        if not isinstance(current, ZoneInfo):
            # Fallback to UTC if somehow the value is not a ZoneInfo
            current = ZoneInfo("Etc/UTC")

        if self._ui_config is None:
            # Fallback to the default enum-based modal if no UI config
            await interaction.response.send_modal(
                SettingModeModal(
                    setting,
                    current,
                    self.set_mode,
                ),
            )
            return

        await interaction.response.send_modal(
            TimezoneModal(
                ui_config=self._ui_config,
                current=current,
                on_submit=self.set_mode,
            ),
        )

    async def set_mode(
        self,
        interaction: discord.Interaction,
        setting:     Setting,
        mode:        SettingChoice,
    ) -> None:
        """
        Write a submitted value and redraw the page.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The modal submission to answer, with the redrawn menu.
        setting : `Setting`
            The setting the modal was opened for.
        mode : `SettingChoice`
            The value the player chose.
        """
        player_id = self._values.player_id
        await self._defer(interaction)

        async with self._service() as service:
            self._values = await service.set_value(player_id, setting, mode)

        value_str = mode.key if isinstance(mode, ZoneInfo) else mode.value
        LOG.debug(
            "User %s (%s) set %s to %s",
            self._user.name,
            player_id,
            setting.value,
            value_str,
        )

        await self.show_page(interaction)
