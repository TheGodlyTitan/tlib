"""
UI
~~
Every interactive component the bot draws, one module per capability
under the kind it belongs to.

`buttons/`, `selects/` and `modals/` are what a player presses, picks
and types into; `pages/` and `views/` arrange them, and `types/` holds
the plain values they pass between each other. A cog holds its
commands, its events and its tasks, and reaches here for everything it
puts on screen — so a component serving two features is one class
rather than two copies, and the cog that triggers it no longer owns
it. The same move `embeds/` made, for the half of the presentation
that answers back.

A page, a view, a component
---------------------------
A `Page` owns one screen state: the embed and the components, built
fresh on every render. A view owns the state behind a sequence of
them, resolves the current page and puts it on screen. A component is
what the page puts there.

Components report and never navigate. A select hands back the row that
was picked, a button hands back the interaction, and the page or view
holding them decides what that means. That is the whole reason one
`CardSelect` can serve a browser, a binder and a search: what differs
between them is the handler, which is passed in.

`selects/generics.py` carries the two bases the concrete selects are
built from, and `buttons/generics.py` the two for buttons;
`pages/base.py` and `views/base.py` do the same for the two
contracts. Anything whose shape is Discord's rather than a feature's —
pagination, the option limit, the back and exit controls — lives in
the kind's own `navigation`, `options` or `pagination` module rather
than under a feature name.

Nothing here imports a cog
--------------------------
Several of these render a value a cog owns, and they take it as a row
rather than importing its type, which is what keeps the dependency
pointing one way. Where a screen needs a shape rather than a value it
names a `Protocol` — `LabelledOption`, `ProfileSection`,
`WishlistHandle` — and the cog satisfies it by having the method,
never by importing it.

The two exceptions are type-only and deliberate: `views/draw.py` and
`views/settings.py` annotate against the config models the cogs
validate, under `TYPE_CHECKING`, the way `bot/embeds/draw.py` already
does. A config section belongs to the feature that declares it, and a
reference a checker reads is not an import edge.

Inside this package, reach for the kind
---------------------------------------
A module in here imports from `..selects` or `...buttons`, never from
`bot.ui`. Importing the root from inside it re-enters an
`__init__.py` that is still running, and whether it works depends on
which line of this file is executing — so the kind packages, which
import nothing from each other, are the only safe target.
"""
from .types   import *
from .buttons import *
from .selects import *
from .modals  import *
from .pages   import *
from .views   import *
