from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.enums import (
        SettingValue,
        Setting,
    )
    from lib.types import (
        SettingValues,
        PlayerID,
    )


__all__ = (
    "PlayerSettings",
)


@dataclass(frozen=True, slots=True)
class PlayerSettings:
    """
    One player's settings as the menu renders them.

    Every member of `Setting` is present in `values`, resolved against
    its default. Which of them a player may see is config's answer and
    is not carried here; `player_id` is always the viewer's own.
    """

    player_id: PlayerID
    values:    SettingValues

    def value(self, setting: Setting, /) -> SettingValue:
        """Return this player's effective value for one setting."""
        return self.values[setting]

    def is_enabled(self, setting: Setting, /) -> bool:
        """
        Return whether one toggle is on for this player.

        Raises
        ------
        ValueError
            If the setting is not a toggle. A choice read as a boolean
            is truthy whichever choice it is, so a setting spelled
            `off` would answer True.
        """
        if not setting.spec.is_toggle:
            raise ValueError(
                f"{setting.value} is not a toggle; use value",
            )

        return bool(self.values[setting])
