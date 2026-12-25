"""
Settings Embeds
~~~~~~~~~~~~~~~
One embed, which every settings menu reuses: the page title and whether
the rows are navigable are passed in, so the general menu and the
notification menu are the same renderer with different arguments.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from typing import Sequence
    from discord import Member, User
    from bot.icons import IconRegistry
    from lib.enums import Setting
    from api.settings import PlayerSettings


__all__ = (
    "SettingsEmbed",
)

class SettingsEmbed(Embed):
    """
    One page of a player's settings, as `/settings` renders it.

    Only ever their own. `/settings` takes no target and the profile
    button appears on nobody else's profile, so there is no viewer to
    distinguish from an owner and nothing here is gated on one.

    Why the embed repeats what the select shows
    ------------------------------------------
    Both list the same settings with the same states, which looks like
    duplication and is the point. A Discord select shows its options
    only while it is open, so a player who has just changed a setting
    would otherwise have to reopen the menu to see what it now is. The
    embed is the state; the select is the control.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        settings: Sequence[Setting],
        values:   PlayerSettings,
        user:     User | Member,
        *,
        title:    str,
        navigate: bool,
    ) -> None:
        self._icons    = icons
        self._settings = settings
        self._values   = values
        self._user     = user
        self._title    = title
        self._navigate = navigate

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)
        self._add_settings()
        self._add_navigation_note()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """The heading and the player."""
        user_icon = self._icons.get_ui("user")
        return (
            f"**```{self._title}```**\n"
            f"> {user_icon} <@{self._user.id}>\n\n"
        )

    # ── Fields ────────────────────────────────────────────────────────────────

    def _add_settings(self) -> None:
        """
        One line per setting on this page, with its state and what it
        does.

        A page with nothing on it says so rather than rendering an
        empty field. The view does not send this case — a page with no
        configured settings is not offered in the navigation select —
        but an embed that renders blank would be the harder failure to
        diagnose if one ever did.
        """
        if not self._settings:
            self.add_field(
                name   = "Nothing to change",
                value  = ">>> -# No settings are available on this page.",
                inline = False,
            )
            return

        lines = [
            self._format(setting)
            for setting in self._settings
        ]

        self.add_field(
            name   = f"{self._icons.get_ui('settings')}   {self._title}",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )

    def _add_navigation_note(self) -> None:
        """
        Point the player at the select that reaches the other pages.

        Only where that select exists. A menu with one configured page
        carries no navigation select, and a note describing a control
        that is not on screen is worse than no note.
        """
        if not self._navigate:
            return

        icon = self._icons.get_ui("info")

        self.add_field(
            name  = "More Settings",
            value = (
                f">>> {icon} **Settings for a specific feature**\n"
                f"-# Each part of the game keeps its own settings. "
                f"Use the second menu below to go to one."
            ),
            inline = False,
        )

    def _format(self, setting: Setting, /) -> str:
        """
        One setting's line: its state, its name, and what it does.

        A toggle's state is the on or off icon. A setting that is not a
        toggle has no such state, so its line names the value it is set
        to instead — otherwise a mode would render as "on" whichever
        mode it was.

        Parameters
        ----------
        setting : `Setting`
            The setting to render.

        Returns
        -------
        `str`
            The line, as two rows of markdown.
        """
        spec = setting.spec

        if spec.is_toggle:
            enabled = self._values.is_enabled(setting)
            icon    = self._icons.get_ui(
                "toggle_on" if enabled else "toggle_off",
            )
            state = ""
        else:
            icon  = self._icons.get_ui("settings")
            val   = self._values.value(setting)
            label = val.key if isinstance(val, ZoneInfo) else val.label
            state = f" — `{label}`"

        return (
            f"{icon} **{setting.label}**{state}\n"
            f"-# {spec.description}"
        )
