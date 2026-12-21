from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from .generics import RowSelect

if TYPE_CHECKING:
    from typing import Sequence
    from lib.enums import AchievementGroup
    from bot.icons import IconRegistry
    from ..types import ItemCallback


__all__ = (
    "AchievementGroupSelect",
)


class AchievementGroupSelect(RowSelect["AchievementGroup"]):
    """
    Switches the page to another group's achievements.

    Only groups the board has an entry in are offered, and the group
    being shown is among them, marked `default` so the select reads as
    where you are rather than only as where you could go. Picking it
    is a redraw and nothing else.

    Each option carries its group's own icon, which is the same glyph
    the page heading shows, so the select and the heading agree about
    where the reader is without either restating the other.

    Absent with nothing to navigate to
    ----------------------------------
    `AchievementsPage` leaves this off when the board has one group,
    the rule `SettingsPage` already follows for its navigation select:
    a control whose only option is the group you are on does nothing.
    Every board today has one group, because every definition on disk
    is a draw achievement.

    No label table
    --------------
    `SettingsPageSelect` keeps one, because a settings page's heading
    is copy rather than its name. A group's label is its name, so
    `AchievementGroup.label` is the whole of it.
    """

    PLACEHOLDER = "Go to a group's achievements..."

    def __init__(
        self,
        icons:    IconRegistry,
        rows:     Sequence[AchievementGroup],
        current:  AchievementGroup | None,
        on_click: ItemCallback[AchievementGroup],
        row:      int | None = None,
    ) -> None:
        self._current = current

        super().__init__(
            icons    = icons,
            rows     = rows,
            on_click = on_click,
            row      = row,
        )

    def _option(self, row: AchievementGroup, /) -> SelectOption:
        return SelectOption(
            label   = row.label,
            value   = row.value,
            emoji   = self._icons.get_enum(row),
            default = row is self._current,
        )
