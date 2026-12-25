from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from lib.enums import SettingGroup

from bot.embeds import SettingsEmbed

from .base import Page
from ..buttons import CallbackButton
from ..selects import (
    SettingChangeSelect,
    SettingsPageSelect,
)

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from discord import (
        Member,
        User,
        ui,
    )
    from lib.enums import Setting
    from api.settings import PlayerSettings
    from bot.icons import IconRegistry
    from api.settings import SettingsAPIConfig
    from bot.ui.config import UIConfig
    from ..views.settings import SettingsView


__all__ = (
    "PAGE_LABELS",
    "SettingsPage",
)


# Each page's heading, which is also its label in the navigation
# select. Player-facing copy, so it lives here rather than on
# `SettingGroup`: a page's label is not derivable from its name the way
# `Setting.label` is, which is the signal that it is wording rather
# than identity.
PAGE_LABELS = {
    SettingGroup.GENERAL:      "General Settings",
    SettingGroup.DRAW:         "Draw Settings",
    SettingGroup.LEVELING:     "Leveling Settings",
    SettingGroup.PROFILE:      "Profile Settings",
    SettingGroup.PAYMENTS:     "Payment Settings",
    SettingGroup.WISHLIST:     "Wishlist Settings",
    SettingGroup.ACHIEVEMENTS: "Achievement Settings",
    SettingGroup.DAILIES:      "Daily Settings",
    SettingGroup.GRADING:      "Grading Settings",
    SettingGroup.BINDER:       "Binder Settings",
}


class SettingsPage(Page):
    """
    One page of a player's own settings, and the way off it.

    Which settings appear comes from config every time this is built,
    so a page configured to show nothing is not offered in the
    navigation select and cannot be reached. With one page configured
    there is no navigation select at all. That is what lets `draw`,
    `profile` and `payments` ship empty and arrive, whole, the day
    their settings are listed.

    Rows are fixed
    --------------
    The settings select, then the navigation select, then the control
    row. Back and Delete Account sit together on the last one so
    neither moves when the navigation select comes or goes, and
    Delete Account is the only danger-styled control in the extension.

    Components
    ----------
    `SettingChangeSelect`
    `SettingsPageSelect`
    `CallbackButton`, for Back and Delete Account
    """

    SELECT_ROW  = 0
    PAGE_ROW    = 1
    CONTROL_ROW = 2

    def __init__(
        self,
        view:   SettingsView,
        icons:  IconRegistry,
        config: SettingsAPIConfig,
        values: PlayerSettings,
        user:   User | Member,
        group:  SettingGroup,
        ui_config: UIConfig | None = None,
    ) -> None:
        self._view   = view
        self._icons  = icons
        self._config = config
        self._values = values
        self._user   = user
        self._group  = group
        self._ui_config = ui_config

    # ── Rows ──────────────────────────────────────────────────────────────────

    @property
    def _settings(self) -> Sequence[Setting]:
        """The settings this page shows, in display order."""
        return self._config.page(self._group)

    @property
    def _pages(self) -> Sequence[SettingGroup]:
        """Every page with something to show, in menu order."""
        return self._config.shown

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return SettingsEmbed(
            self._icons,
            self._settings,
            self._values,
            self._user,
            title    = PAGE_LABELS[self._group],
            navigate = len(self._pages) > 1,
        )

    def build_items(self) -> list[ui.Item]:
        """
        Assemble the settings select, the navigation select, and the
        control row.

        A page with no settings carries no settings select: Discord
        rejects a select with no options, and a page is only reachable
        while config lists something for it, so this is the guard
        rather than the case. The control row is added either way,
        because the way off a page does not depend on what is on it.

        Returns
        -------
        `list[ui.Item]`
            Every component, in row order.
        """
        items: list[ui.Item] = []

        if self._settings:
            items.append(
                SettingChangeSelect(
                    icons     = self._icons,
                    rows      = self._settings,
                    values    = self._values,
                    on_click  = self._view.change_setting,
                    ui_config = self._ui_config,
                    row       = self.SELECT_ROW,
                ),
            )

        items.extend(self._build_navigation())
        items.extend(self._build_controls())
        return items

    def _build_navigation(self) -> list[ui.Item]:
        """
        The navigation select, unless there is nowhere to navigate.

        Nothing to navigate between is not a select holding one
        disabled option; it is no select.

        Returns
        -------
        `list[ui.Item]`
            The select, or nothing.
        """
        pages = self._pages

        if len(pages) < 2:
            return []

        return [
            SettingsPageSelect(
                icons    = self._icons,
                rows     = pages,
                labels   = PAGE_LABELS,
                current  = self._group,
                on_click = self._view.go_page,
                row      = self.PAGE_ROW,
            ),
        ]

    def _build_controls(self) -> list[ui.Item]:
        """
        Back, and the button that ends the account.

        Returns
        -------
        `list[ui.Item]`
            Both, in that order, on `CONTROL_ROW`.
        """
        return [
            CallbackButton(
                on_click = self._view.on_back,
                emoji    = self._icons.get_ui("arrow_left_line"),
                label    = "Back",
                row      = self.CONTROL_ROW,
            ),
            CallbackButton(
                on_click = self._view.on_delete,
                emoji    = self._icons.get_ui("trash"),
                label    = "Delete Account",
                style    = ButtonStyle.danger,
                row      = self.CONTROL_ROW,
            ),
        ]
