"""
UI Types
~~~~~~~~
The values the components pass around, and the shapes they ask of what
they are handed.

`generics.py` carries the two callback aliases every component reports
through and the `LabelledOption` shape a select needs of a row.
Everything else is named for the feature whose screens use it:
`admin/` the panel's section, scope and action vocabulary, `binder.py`
how much of a collection a table is showing, `catalog.py` a browser's
filter and order options, and `profile.py` the one thing a cog must
offer to appear on a profile.

These are here rather than beside the cogs that used to own them
because a value a page renders is read by the view, the page, the
select and the embed — four modules in this package and one beside it.
Keeping it under one cog meant `bot/embeds/admin` imported
`bot.cogs.admin.types` to annotate a figure it was only drawing.

Nothing here imports a cog, and nothing here draws anything: these are
plain enums, dataclasses, aliases and protocols. What is built from
them is `pages/` and `views/`.
"""
from .generics import *
from .binder   import *
from .catalog  import *
from .grading  import *
from .profile  import *
from .admin    import *
