"""
Admin Embeds
~~~~~~~~~~~~
Everything the `/admin` panel renders: the control panel it opens on,
the six analytics scopes, the extension and player tools, and the two
results an action reports through.

A directory and not a module, unlike its neighbours here, because
fifteen embeds over fourteen hundred lines is not something a reader
opens to find one of them. The grouping is still one capability, so
the package re-exports as a module would and `embeds/__init__` stars
it in alongside the rest.

Nothing here imports the admin cog at runtime. Two of these list the
panel's own vocabulary — the sections, the analytics scopes — and
take it as a `LabelledOption` sequence from the page that owns it,
which is what keeps this side of the layering clean.
"""
from .admin_menu          import AdminMenuEmbed
from .bot_analytics       import BotAnalyticsEmbed
from .game_analytics      import GameAnalyticsEmbed
from .command_analytics   import CommandAnalyticsEmbed
from .database_analytics  import DatabaseAnalyticsEmbed
from .account_analytics   import AccountAnalyticsEmbed
from .economy_analytics   import EconomyAnalyticsEmbed
from .content_analytics   import ContentAnalyticsEmbed
from .draw_analytics      import DrawAnalyticsEmbed
from .extension_controls  import ExtensionControlsEmbed
from .player_inspector    import PlayerInspectorEmbed
from .operations          import OperationsEmbed
from .simulator           import SimulatorEmbed
from .operation_result    import OperationResultEmbed
from .action_result       import ActionResultEmbed


__all__ = (
    "AdminMenuEmbed",
    "BotAnalyticsEmbed",
    "GameAnalyticsEmbed",
    "CommandAnalyticsEmbed",
    "DatabaseAnalyticsEmbed",
    "AccountAnalyticsEmbed",
    "EconomyAnalyticsEmbed",
    "ContentAnalyticsEmbed",
    "DrawAnalyticsEmbed",
    "ExtensionControlsEmbed",
    "PlayerInspectorEmbed",
    "OperationsEmbed",
    "SimulatorEmbed",
    "OperationResultEmbed",
    "ActionResultEmbed",
)
