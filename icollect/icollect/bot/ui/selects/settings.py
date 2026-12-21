from __future__ import annotations
from typing import TYPE_CHECKING

from zoneinfo import ZoneInfo

from discord import SelectOption

from lib.enums import Setting, SettingGroup

from .generics import RowSelect

if TYPE_CHECKING:
    from typing import (
        Sequence,
        Mapping,
    )
    from bot.icons import IconRegistry
    from api.settings import PlayerSettings
    from bot.ui.config import UIConfig
    from ..types import ItemCallback


__all__ = (
    "SettingChangeSelect",
    "SettingsPageSelect",
)


class SettingChangeSelect(RowSelect["Setting"]):
    """
    Picks which setting on this page to change.

    Single-selection: one setting changes per interaction. The earlier
    menu toggled several at once, which a multi-select made natural and
    a mode setting makes wrong — picking a toggle and a mode together
    has no single gesture that finishes both, since one writes
    immediately and the other has to open a modal first.

    Picking a toggle *is* the change. There is no Apply button, so
    nothing on screen can disagree with the rows. Picking a mode opens
    the modal instead, and the write happens when that is submitted.

    Each option carries its current state as its emoji, which is what
    makes the select readable on its own rather than only alongside the
    embed listing the same settings.

    Why nothing is marked `default`
    -------------------------------
    The write has already happened by the time this is rebuilt, so a
    pre-selected option would show a change as still pending after it
    had been applied, and picking it again would undo it.

    The option list stays inside Discord's limit because a page's
    config list does: the largest page holds four settings.
    """

    PLACEHOLDER = "Select a setting to change..."

    def __init__(
        self,
        icons:    IconRegistry,
        rows:     Sequence[Setting],
        values:   PlayerSettings,
        on_click: ItemCallback[Setting],
        ui_config: UIConfig | None = None,
        row:      int | None = None,
    ) -> None:
        self._values = values
        self._ui_config = ui_config

        super().__init__(
            icons    = icons,
            rows     = rows,
            on_click = on_click,
            row      = row,
        )

    def _option(self, row: Setting, /) -> SelectOption:
        """
        A toggle shows its state as its emoji. A mode has no on or off
        to show, so it carries the menu's own icon and states the
        current mode in its description instead — which is the one
        thing a player picking it needs to know.
        """
        spec = row.spec

        if spec.is_toggle:
            emoji       = self._icons.get_toggle(self._values.is_enabled(row))
            description = spec.description
        elif row == Setting.ACCOUNT_TIMEZONE:
            emoji       = self._icons.get_ui("settings")
            # Use UIConfig to get the label for the timezone
            current = self._values.value(row)
            if isinstance(current, ZoneInfo) and self._ui_config is not None:
                label = self._ui_config.get_label(current.key)
                if label is None:
                    label = current.key
                description = f"Currently: {label}"
            else:
                # Fallback to the value's string representation
                description = f"Currently: {current.key if isinstance(current, ZoneInfo) else str(current)}"
        else:
            emoji       = self._icons.get_ui("settings")
            description = f"Currently: {self._values.value(row).label}"

        return SelectOption(
            label       = row.label,
            value       = row.value,
            description = description[:100],
            emoji       = emoji,
        )


class SettingsPageSelect(RowSelect["SettingGroup"]):
    """
    Switches the menu to another feature's settings page.

    Sits below the select that changes a setting, so the controls read
    top to bottom as "change something here" then "go somewhere else".

    Replaces the row of page buttons the earlier menu carried. Five
    pages would have been five buttons on a row that holds five, which
    leaves no room for the sixth feature and none for the Back and
    Delete Account buttons to stay on a row of their own.

    Only pages with something on them are offered, and the page being
    shown is among them, marked `default` so the select reads as where
    you are rather than only as where you could go. Picking it is a
    redraw and nothing else.

    Absent with nothing to navigate to
    ----------------------------------
    `SettingsView` leaves this off entirely when one page is
    configured, for the reason the page buttons used to go: a control
    whose only option is the page you are on does nothing.
    """

    PLACEHOLDER = "Go to a feature's settings..."

    # Each page's emoji. A page's icon is a judgement about what the
    # feature looks like rather than anything derivable, which is why
    # it is a table and not a property on `SettingGroup`. The same
    # reason `PAGE_LABELS` sits beside `SettingsPage`.
    PAGE_ICONS: Mapping[SettingGroup, str] = {
        SettingGroup.GENERAL:      "settings",
        SettingGroup.DRAW:         "playing_cards",
        SettingGroup.LEVELING:     "sparkles",
        SettingGroup.PROFILE:      "circle_user_round",
        SettingGroup.PAYMENTS:     "hand_coins",
        SettingGroup.WISHLIST:     "star",
        SettingGroup.ACHIEVEMENTS: "trophy",
        SettingGroup.DAILIES:      "gift",
        SettingGroup.GRADING:      "medal",
        SettingGroup.BINDER:       "book_image",
    }

    def __init__(
        self,
        icons:    IconRegistry,
        rows:     Sequence[SettingGroup],
        labels:   Mapping[SettingGroup, str],
        current:  SettingGroup,
        on_click: ItemCallback[SettingGroup],
        row:      int | None = None,
    ) -> None:
        self._labels  = labels
        self._current = current

        super().__init__(
            icons    = icons,
            rows     = rows,
            on_click = on_click,
            row      = row,
        )

    def _option(self, row: SettingGroup, /) -> SelectOption:
        return SelectOption(
            label   = self._labels[row],
            value   = row.value,
            emoji   = self._icons.get_ui(self.PAGE_ICONS[row]),
            default = row is self._current,
        )
