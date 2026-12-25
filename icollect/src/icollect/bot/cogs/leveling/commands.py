from __future__ import annotations
from typing import TYPE_CHECKING

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    resolve_error_embed,
    LevelEmbed,
)
from bot.checks import (
    resolve_status,
    is_registered,
    status_error,
    defer,
)
from bot.utils import respond
from bot.ui import ProfileEntry

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from lib.types import PlayerID
    from api.leveling import PlayerProgression
    from bot.client import BotClient
    from .config import LevelingCogConfig


__all__ = (
    "COG_NAME",
    "LevelingCommands",
)


# The cog's registered name, which is how the profile reaches this
# extension without importing it. Copying `wishlist.commands.COG_NAME`:
# a constant rather than a literal at each call site, so a rename is
# one edit and the tests assert it.
COG_NAME = "leveling"


class LevelingCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "Your level, your XP, and what you unlock next",
):
    """
    The command for viewing your own progression.

    Commands
    --------
    `/level`

    Why there is no target
    ----------------------
    `/level` takes no user, and the profile button carries none. XP is
    private: a player may see their own and nobody else's, and the way
    that is enforced is that no code path here can be handed somebody
    else's ID. A `user` parameter guarded by an `is_self` branch would
    be one `or` away from leaking, and a context menu — which every
    other player-facing extension here has — cannot be anything *but*
    aimed at another player, which is why this extension has none.

    A player's *level* is public and stays on the profile, which is
    the page built to be read by anyone.

    Reading the page writes
    -----------------------
    `LevelingService.load` grants any unlock the player has reached and
    does not hold, so opening this page is a write. That is what makes
    the unlock table self-healing for players who predate it, and it
    is why `_load` goes through `get_service`, whose session commits.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: LevelingCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /level ────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "level",
        description = "View your level, XP and next unlock.",
    )
    @is_registered()
    @defer(ephemeral=True)
    async def level(self, interaction: discord.Interaction) -> None:
        """View your own progression."""
        await self._show(interaction)

    # ── Profile Section ───────────────────────────────────────────────────────

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        The level page's option on a profile, or None.

        Satisfies `ProfileSection` structurally; this package never
        imports the profile to say so.

        Returns nothing on somebody else's profile, which is the case
        the protocol was written for — `ProfileSection` names a
        self-only section as the reason `is_self` is passed at all.
        The page shows XP, so an option opening it has no business on
        a profile that is not the viewer's.

        Parameters
        ----------
        target_id : `PlayerID`
            The player whose profile is being rendered. Unused: the
            page is always the viewer's own, so there is no target to
            carry.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `ProfileEntry` | `None`
            The option, or None on another player's profile or while
            the extension is switched off.
        """
        if not is_self or not self._enabled:
            return None

        return ProfileEntry(
            label    = "Level",
            summary  = "Your XP, and what the next level unlocks",
            icon     = "xp",
            on_click = self._open_from_profile,
        )

    async def _open_from_profile(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Show the viewer their level page, from the profile.

        A second entry point onto `_show`, which is why the account
        guard is repeated here: a component carries no check
        decorators, and the profile's own `is_registered` gated the
        profile rather than this. Copying `wishlist`'s profile path,
        for the same reason.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        """
        user   = interaction.user
        status = await resolve_status(self._bot, user.id)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, self._bot.icons, user)
            await respond(interaction, embed=embed)
            return

        await self._show(interaction)

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def _enabled(self) -> bool:
        """
        Whether the extension's switch is currently on.

        Read live rather than captured, because the admin panel flips
        it on the loaded config at runtime.
        """
        return self._config.enabled

    # ── Rendering ─────────────────────────────────────────────────────────────

    async def _show(self, interaction: discord.Interaction) -> None:
        """
        Load the invoker's progression and answer the interaction with
        it.

        Reached from the command, which `@defer` has already
        deferred, and from the profile button, which nothing has —
        `respond` picks the right call from the interaction's own
        state either way.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        progression = await self._load(interaction.user.id)

        await respond(
            interaction,
            embed = LevelEmbed(
                self._bot.icons,
                progression,
                interaction.user,
                bar_width = self._config.bar_width,
            ),
        )

    async def _load(self, player_id: PlayerID) -> PlayerProgression:
        """
        Read one player's progression over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read, always the invoker's own.

        Returns
        -------
        `PlayerProgression`
            Their standing on the curve.
        """
        async with self._bot.api.leveling() as service:
            return await service.load(player_id)

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        `bot.handler` carries the whole of it, including why an error
        this cog does not recognise still has to be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
