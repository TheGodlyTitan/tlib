from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from bot.embeds import BroadcastedDrawEmbed

if TYPE_CHECKING:
    import discord
    from bot.client import BotClient
    from .config import (
        TierColorsConfig,
        BroadcastConfig,
    )
    from api.draw import DrawResult


__all__ = (
    "DrawBroadcast",
)


LOG = logging.getLogger(__name__)


class DrawBroadcast:
    """
    Announces very rare draws to the configured channel.

    Never fails a draw
    ------------------
    Every failure here is swallowed and logged. The draw is already
    committed by the time a broadcast is attempted — the player owns the
    card — so an unreachable channel, a revoked permission or a deleted
    webhook must not turn a successful pull into an error message. The
    announcement is a courtesy to the server; the card is the thing the
    player asked for.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: BroadcastConfig,
        colors: TierColorsConfig,
    ) -> None:
        self._bot    = bot
        self._config = config
        self._colors = colors

    # ── Target ────────────────────────────────────────────────────────────────

    @property
    def channel(self) -> discord.abc.Messageable | None:
        """
        The broadcast channel, resolved from the bot's cache.

        Returns
        -------
        `discord.abc.Messageable` | `None`
            The channel, or None if the bot cannot see it — not in the
            guild, no access, or the id is wrong.
        """
        return self._bot.get_channel(self._config.channel_id)

    # ── Eligibility ───────────────────────────────────────────────────────────

    def is_eligible(self, result: DrawResult, /) -> bool:
        """
        Whether a draw is rare enough to announce.

        Parameters
        ----------
        result : `DrawResult`
            The completed draw.

        Returns
        -------
        `bool`
            True when broadcasting is on and the pull's odds are at or
            below the threshold. Rarer means *lower* odds, so the
            comparison is `<=` — the previous version computed the
            inverse into a variable it then named `eligible`, returned
            `False` when it was true, and logged `not eligible`. It
            behaved correctly and read as a bug, which is its own cost.
        """
        if not self._config.enabled:
            return False

        if result.odds <= 0:
            # A granted print, not a rolled one — there are no odds to
            # judge, and announcing an admin grant as a lucky pull would be
            # a lie to the whole server.
            return False

        eligible = result.odds <= self._config.threshold

        LOG.debug(
            "Broadcast check for %s: odds=%.10f threshold=%.10f -> %s",
            result.card.name,
            result.odds,
            self._config.threshold,
            eligible,
        )
        return eligible

    # ── Sending ───────────────────────────────────────────────────────────────

    async def send(
        self,
        user:   discord.User,
        result: DrawResult,
    ) -> None:
        """
        Announce a draw, or log why it could not be announced.

        Parameters
        ----------
        user : `discord.User`
            The player who drew.
        result : `DrawResult`
            The draw to announce.
        """
        channel = self.channel

        if channel is None:
            LOG.warning(
                "Broadcast channel %d not found — skipping broadcast of %s "
                "for %s (%s).",
                self._config.channel_id,
                result.card.name,
                user.name,
                user.id,
            )
            return

        icons = self._bot.icons
        embed = BroadcastedDrawEmbed(icons, user, result, self._colors)

        try:
            await channel.send(embed=embed)
        except Exception:
            LOG.exception(
                "Failed to broadcast %s for %s (%s) to channel %d.",
                result.card.name,
                user.name,
                user.id,
                self._config.channel_id,
            )
            return

        LOG.info(
            "Broadcast %s (1 in %s) drawn by %s (%s).",
            result.card.name,
            f"{round(1 / result.odds):,}",
            user.name,
            user.id,
        )
