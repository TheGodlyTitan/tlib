"""
Payments
~~~~~~~~
Player-to-player currency transfers, and the history a player reads
them back from. One command opens one form, and every movement it
makes lands in the payment log alongside the draws, grants and
adjustments that wrote there first.

The log rows themselves belong to `icollect.api.economy`, which buffers
them. What this extension owns is the transfer, its refusals, the
receipt the recipient is sent, and `PaymentThrottle`, the process
state that decides how often a player may send.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import PaymentsCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "3.0.0"
__all__ = (
    "PaymentsCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the payments extension's cog and the throttle it shares.

    The throttle is built here rather than inside the cog so a reload
    of the extension starts every window fresh, which is the same thing
    a restart does.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import PaymentsCommands

    config = bot.app_config.discord.payments

    await bot.add_cog(PaymentsCommands(bot, config))
