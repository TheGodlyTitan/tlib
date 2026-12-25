"""
Views
~~~~~
One view is one message's component tree over time: it holds the
state, resolves a `Page` from it, and puts that page on screen.

`base.py` carries both bases. `BaseView` holds what every view needs
whether it pages or not: the answer to a component that raises, which
`ui.View` leaves to the application and no view here supplied.
`PagedView` adds the paging, doing the last two of resolve-and-render
for every view that does page. Only the state differs between
features: the binder holds a scope, its filters and one copy, the
catalog holds a series, an expansion, a card and a search, the admin
panel a section and a scope, a transaction list a page number. So a subclass implements
`_current_page` and inherits the rest.

Not every view pages
--------------------
`draw`, `challenge` and `profile` extend `BaseView` directly. A
draw's controls sit on one message that never changes screen, and a
profile's navigation row is built once from whatever the configured
sections hand back. Paging is a mechanism, not a requirement.

A view with one screen still has a page, though: `settings` and
`wishlist` each resolve one, which is what puts them on the single
response path rather than on a send of their own.

Why not beside the cogs
-----------------------
A view was the one Discord-facing module a cog could not re-export
from its package root without charging every importer the whole
client, which is the rule
`tests/bot/test_extension_root_imports.py` guards. Moving them
here settles it: a cog's root carries its config and its `setup`, and
the cog that opens a view imports it from `bot.ui` like any other
component.
"""
from .base import (
    PagedView,
    BaseView,
)
from .achievements import AchievementsView
from .challenge import ChallengeView
from .payments  import TransactionsView
from .settings  import SettingsView
from .wishlist import WishlistView
from .profile  import ProfileView
from .catalog  import CatalogView
from .grading  import GradingView
from .dailies  import DailyView
from .binder import BinderView
from .admin  import AdminView
from .draw   import DrawView


__all__ = (
    "AchievementsView",
    "ChallengeView",
    "SettingsView",
    "WishlistView",
    "TransactionsView",
    "ProfileView",
    "CatalogView",
    "GradingView",
    "DailyView",
    "BinderView",
    "PagedView",
    "AdminView",
    "BaseView",
    "DrawView",
)
