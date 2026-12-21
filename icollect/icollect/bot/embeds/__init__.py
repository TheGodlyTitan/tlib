"""
Embeds
~~~~~~
Every embed the bot sends, one module per capability.

They live here rather than in the cog that triggers them because an
embed is not local to its trigger: a draw grants XP and has to send a
level-up notice, a settings menu confirms a deletion, a payment refuses
on the sender's account status. Each of those used to be a cog reaching
into another cog's `embeds/` package. Now every one of them imports from
here, and no cog imports another cog.

`errors.py` holds every refusal whose wording is fixed — the layout is
declared once on `ErrorEmbed` and a subclass is six lines. A refusal
that has to interpolate runtime state builds its own description and
sits in the module for the feature it refuses.

`resolver.py` is the other direction: one exception in, the embed that
explains it out. It imports from every module here, so it is star-ed in
last, and it is the only reason a cog needs to know which module a
refusal lives in — which is none.

Every embed takes `icons` first and resolves at least one glyph through
it. Nothing here reads config or calls a service; what an embed renders
is passed in.

`helpers/` holds the rendering none of them owns: a span of seconds
as words, an on/off state, a progress bar, a unit that agrees with
its count.

Why `admin/` is a package
-------------------------
Every other capability here is one module. The admin panel is fifteen
embeds and fourteen hundred lines, which is a directory by the same
rule the rest of the tree follows, and it stars in from there like
any of the others.

The two of them that list the panel's own vocabulary take it as a
`LabelledOption` sequence rather than importing `admin/types/`. That
is what keeps this package off an `embeds/` -> `cogs/` edge back up
through the strata, and keeps `import icollect.bot.embeds` from
loading the admin cog.
"""

__version__ = "3.3.0"

from .helpers      import *
from .errors       import *
from .features     import *
from .accounts     import *
from .achievements import *
from .binder       import *
from .catalog      import *
from .dailies      import *
from .draw         import *
from .grading      import *
from .levels       import *
from .payments     import *
from .profile      import *
from .settings     import *
from .wishlist     import *
from .admin        import *
from .resolver     import *
