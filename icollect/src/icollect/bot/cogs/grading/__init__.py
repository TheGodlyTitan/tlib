"""
Grading
~~~~~~~
Sending a copy away to be appraised, and claiming it back with a grade
on it. One command, and a board of slots behind it.

`GradingView` is not re-exported. It is a `discord.ui.View`, so putting
it on the root would make importing this package for its config load
`icollect.bot.ui` and the client behind it — which
`test_extension_root_imports` enforces. The cog imports it from
`bot.ui`.

The service is `icollect.api.grading`
-------------------------------------
This package is the Discord half: the command, the select, the modals
and the four pages, over the embeds in `icollect.bot.embeds`.
`GradingService` owns what a submission costs, how long it takes, which
copies are eligible and what grade one rolls, and knows nothing about
any of this.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import GradingCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "1.4.0"
__all__ = (
    "GradingCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the grading extension's cog.

    No context menu. A menu is aimed at another player or another
    message, and a submission is made against a copy the invoker owns,
    so there is nothing for one to act on. The copy is reached from the
    binder instead, which renders this cog's `copy_items` on its copy
    page.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import GradingCommands

    config = bot.app_config.discord.grading

    await bot.add_cog(GradingCommands(bot, config))
