"""
Admin
~~~~~
The admin panel's half that is neither a cog nor a component.

`ProcessStats` reads the running client, `OperationsService` re-runs
the startup pipeline's stages against it, and `types.py` holds what
the two of them return. All three are Discord-client code — they take
a `BotClient` and one of them returns a `discord.File` — so none of
them belongs in `icollect.api`, and none of them is a cog, a view or a
page, so none belongs in `bot/cogs/admin` or `bot/ui` either.

`AdminSection`, `AnalyticsScope` and `PlayerAction` are not here.
Those three are the panel's screen vocabulary rather than anything the
process knows about itself, and they satisfy `LabelledOption`, so they
live with the components that render them in `bot.ui.types`.

The game's own figures are `icollect.api.analytics` and a moderation
action's outcome is `icollect.api.moderation`; both are imported from
there by whoever renders them.
"""
from .process_stats import ProcessStats
from .operations    import OperationsService
from .types import (
    AnalyticsSnapshot,
    OperationResult,
    CommandStats,
    BotStats,
)


__all__ = (
    "OperationsService",
    "AnalyticsSnapshot",
    "OperationResult",
    "CommandStats",
    "ProcessStats",
    "BotStats",
)
