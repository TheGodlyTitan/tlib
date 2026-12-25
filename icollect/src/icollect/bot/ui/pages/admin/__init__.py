"""
Admin Pages
~~~~~~~~~~~
One page per panel. A page builds the embed and components for the state
it is handed and navigates nothing — `AdminView` owns every transition,
and constructs a fresh page on each render so none of them hold state
that could disagree with what is on screen.
"""
from .base                import AdminPage
from .menu                import AdminMenuPage
from .bot_analytics       import BotAnalyticsPage
from .game_analytics      import GameAnalyticsPage
from .analytics_scope     import AnalyticsScopePage
from .extension_controls  import ExtensionControlsPage
from .player_inspector    import PlayerInspectorPage
from .operations          import OperationsPage
from .simulator           import SimulatorPage


__all__ = (
    "AdminPage",
    "AdminMenuPage",
    "BotAnalyticsPage",
    "GameAnalyticsPage",
    "AnalyticsScopePage",
    "ExtensionControlsPage",
    "PlayerInspectorPage",
    "OperationsPage",
    "SimulatorPage",
)
