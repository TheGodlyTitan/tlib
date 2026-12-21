from __future__ import annotations
from typing import TYPE_CHECKING

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import resolve_error_embed
from bot.checks import (
    resolve_status,
    is_registered,
    status_error,
    defer,
)
from bot.utils import respond
from bot.ui import (
    ProfileEntry,
    AchievementsView,
)

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from lib.types import PlayerID
    from bot.client import BotClient
    from api.achievements import AchievementBoard
    from .config import AchievementsCogConfig


__all__ = (
    "COG_NAME",
    "AchievementCommands",
)


# The cog's registered name, which is how the profile reaches this
# extension without importing it. Copying `leveling.commands.COG_NAME`:
# a constant rather than a literal at each call site, so a rename is
# one edit and the tests assert it. It is also the key
# `AchievementsCogConfig` sits under on `DiscordConfig`, which is what
# lets `ExtensionGate` find this cog's switch.
COG_NAME = "achievements"


class AchievementCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "What you have earned by playing, and what is left",
):
    """
    The command for viewing your own achievements.

    Commands
    --------
    `/achievements`

    Why there is no target
    ----------------------
    `/achievements` takes no user, and the profile button carries
    none. The page lists every achievement a player has not earned
    along with its description, which is the hint for how to earn it,
    so the page a player reads is written for them. A `user` parameter
    guarded by an `is_self` branch would be one `or` away from handing
    somebody else's reader the same list, and the hidden entries are
    the half that would matter.

    What another player is shown is a count, and the profile is where
    it goes: `ProfileEmbed` renders "earned of total" for whoever the
    profile is about, read through `AchievementService.load` and
    narrowed to the two figures before it leaves the profile cog. A
    public page listing the entries behind that count is a further
    screen and nothing here blocks one.

    Reading the page writes nothing
    -------------------------------
    Opening this cannot earn an achievement. `load` reads the rows and
    arranges the definitions against them; the evaluation that earns
    one runs on the action that advanced it. That is what keeps the
    page honest about being a page.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: AchievementsCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /achievements ─────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "achievements",
        description = "View what you have earned, and what is left.",
    )
    @is_registered()
    @defer(ephemeral=True)
    async def achievements(self, interaction: discord.Interaction) -> None:
        """View your own achievements."""
        await self._show(interaction)

    # ── Profile Section ───────────────────────────────────────────────────────

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        The achievements page's option on a profile, or None.

        Satisfies `ProfileSection` structurally; this package never
        imports the profile to say so.

        Returns nothing on somebody else's profile, which is the case
        the protocol was written for. The page carries the hints for
        what its reader has not earned, so an option opening it has no
        business on a profile that is not the viewer's.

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
            label    = "Achievements",
            summary  = "What you have earned, and what is left",
            icon     = "trophy",
            on_click = self._open_from_profile,
        )

    async def _open_from_profile(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Show the viewer their achievements, from the profile.

        A second entry point onto `_show`, which is why the account
        guard is repeated here: a component carries no check
        decorators, and the profile's own `is_registered` gated the
        profile rather than this. Copying `leveling`' profile path, for
        the same reason.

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
        Load the invoker's board and answer the interaction with it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        # The command arrives deferred and the profile button does
        # not. `show_page` only ever edits, so an ephemeral deferral
        # is what opens the page beside the profile rather than over
        # it. Copying `wishlist`, for the same reason.
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        view = AchievementsView(
            icons = self._bot.icons,
            board = await self._load(interaction.user.id),
            user  = interaction.user,
        )
        await view.show_page(interaction)

    async def _load(self, player_id: PlayerID) -> AchievementBoard:
        """
        Read one player's board over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read, always the invoker's own.

        Returns
        -------
        `AchievementBoard`
            What they hold, and what is left.
        """
        async with self._bot.api.achievements() as service:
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
