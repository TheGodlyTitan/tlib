"""
Pages
~~~~~
One page is one screen state: the embed it shows and the components it
puts under it, built fresh on every render and holding no state of its
own.

`base.py` carries the two every page is built from — `Page`, which is
the contract, and `ListPage`, which adds slicing a row set down to the
current page and building the pagination controls around it. The rest
are named for the feature whose screens they are, and a feature with
more than one screen is a directory of them.

A page does not navigate
------------------------
It renders what it is handed and reports a press back to the view it
belongs to, which is the whole reason a page can be constructed from
scratch every time: nothing is remembered here. `ListPage` is generic
over its view, so a page states which view it reports to and is typed
against that one rather than against the base of every view.

Why not beside the cogs
-----------------------
These were eight `pages/` directories under `bot/cogs/`, one per
feature, so a cog's package held both the commands a player types and
the screens they open. They draw nothing a cog owns: an embed comes
from `bot.embeds`, a component from the kind packages beside this one,
and the figures from `icollect.api`. What is left in a cog is the
command, the event and the task.
"""
from .base import (
    ListPage,
    Page,
)
from .achievements import AchievementsPage
from .payments import TransactionsPage
from .wishlist import WishlistPage
from .dailies import DailyHomePage
from .settings import (
    PAGE_LABELS,
    SettingsPage,
)
from .grading  import *
from .binder   import *
from .catalog  import *
from .admin    import *
