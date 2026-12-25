"""
Admin Types
~~~~~~~~~~~
The admin panel's screen vocabulary: which panel, which analytics
scope, and which action on a player.

Three `StrEnum`s, each carrying `label`, `summary` and `icon`, which is
exactly `LabelledOption` — so one `LabelledSelect` serves all three
and the menu select, the page router and the "where am I" heading all
read the same member rather than agreeing three times.

The figures a panel renders are not here. `BotStats`, `CommandStats`,
`AnalyticsSnapshot` and `OperationResult` live with what produces them
in `icollect.bot.admin`, the game's own figures are
`icollect.api.analytics`, and a moderation action's outcome is
`icollect.api.moderation`.
"""
from .section import AdminSection
from .scope   import AnalyticsScope
from .action  import PlayerAction


__all__ = (
    "AnalyticsScope",
    "AdminSection",
    "PlayerAction",
)
