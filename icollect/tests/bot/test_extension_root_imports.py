"""
A cog's package root may not drag anything in behind it.

`icollect/bot/__init__.py` imports `.client`, so reaching any
`bot` leaf loads `BotClient`, the icon registry, the shared
embeds and the UI helpers: 27 modules, whether the importer wanted them
or not. A cog root that re-exports one Discord-facing name charges
whatever that name pulls to everyone who imports the package for
anything else.

That is what this used to cost. Importing `binder/service.py`, a module
with no Discord import of its own, loaded `discord.app_commands` and 187
`icollect` modules, because the accounts root it imported re-exported
`resolve_error_embed`, which pulls the embeds and `bot.icons`.
Every root is now under that rule, and this is the guard.

Measured against a baseline, since phase 11
-------------------------------------------
The cogs are `bot.cogs.*` now, and Python runs every parent
package on the way to a leaf — so importing one unavoidably loads
`bot` and everything its root imports. Asserting on an empty
set stopped being possible, and the rule did not change: what this
compares is a cog root against `import bot` alone, and the only
module it may add is `bot.cogs` itself.

A root is free to export config, plain types, and a service. What it may
not export is a cog, a view, an embed, a check predicate, or an error
based on one of those. The owning cog's modules import those from the
module that defines them, which costs the same at the point of use and
nothing anywhere else.

Sibling of `test_extension_import_cycle.py`, which guards the related
rule that no cog imports `bot` by its package root.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest

if TYPE_CHECKING:
    from typing import Mapping


EXTENSIONS_ROOT = Path(__file__).parents[2] / "icollect" / "bot" / "cogs"

NAMES = sorted(
    path.parent.name
    for path in EXTENSIONS_ROOT.glob("*/__init__.py")
)


def test_every_extension_was_discovered() -> None:
    # A glob that silently matched nothing would make every case below
    # pass by never running.
    assert len(NAMES) == 13, NAMES


@pytest.mark.parametrize("name", NAMES)
def test_a_cog_root_imports_no_bot_module_of_its_own(
    name:          str,
    import_deltas: Mapping[str, list[str]],
) -> None:
    """
    Read off the batched probe, not off this interpreter.

    `sys.modules` is process-wide, so by the time this suite runs the
    cogs are loaded and the check would pass for every one of them no
    matter what its root does. The probe's interpreter imports `bot`
    first and measures each cog against that, which is the baseline
    the docstring above describes.
    """
    added = [
        key
        for key in import_deltas[f"bot.cogs.{name}"]
        if key.startswith("bot")
        and not key.startswith(f"bot.cogs.{name}")
    ]

    assert added == ["bot.cogs"], (
        f"bot.cogs.{name} pulls more of bot than "
        f"importing bot already does: {added}. "
        f"Something on its package root reaches a Discord-facing module. "
        f"Export it from its own module instead and let the cogs import "
        f"it from there."
    )
