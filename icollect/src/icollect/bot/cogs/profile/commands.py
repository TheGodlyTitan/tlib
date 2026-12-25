from __future__ import annotations
from typing import TYPE_CHECKING

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    ProfileUnavailableEmbed,
    ProfileEmbed,
)
from bot.checks import (
    requires_extension,
    is_registered,
    defer,
)
from bot.utils import respond

from bot.ui import ProfileView

if TYPE_CHECKING:
    from lib.types import PlayerID
    from bot.client import BotClient
    from .config import ProfileCogConfig
    from api.profiles import PlayerProfile


class ProfileCommands(
    ExtensionGate,
    commands.Cog,
    name        = "profile",
    description = "View your own or another player's profile",
):
    """
    Commands for viewing a player's standing.

    Commands
    --------
    `/me`
    `/profile <user>`

    The profile is a hub
    --------------------
    `_show` sends a `ProfileView` alongside the embed, built from the
    `sections` list in config. The profile itself knows none of the
    features it links to; see `view.py`.

    Three entry points, one renderer
    --------------------------------
    `/me`, `/profile` and the `View Profile` context menu all resolve a
    target and hand it to `_show`. `/me` is `/profile` with the target
    fixed to the invoker rather than a second code path, so the two
    cannot drift in what they display.

    The context menu is built in `setup` and reaches this cog by two of
    its members: `view_profile` is its callback and
    `cog_app_command_error` is its error handler. Neither the cog's
    `interaction_check` nor its error handler apply to a menu on their
    own, which is why the callback carries its own guards and why the
    handler is attached to the menu by hand. See `context_menu.py`.

    Every guard is about the invoker
    --------------------------------
    `is_registered` resolves `interaction.user` and nothing else, so it
    answers "may this player use the command", never "may they look at
    that target". A player with no account cannot browse other
    players' profiles, which is the decision rather than a side effect.

    Whether the *target* has a profile is a property of the target, not
    a refusal: `ProfileService.load` answers for any Discord ID, and
    `_show` renders `ProfileUnavailableEmbed` when there is nothing to
    display.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: ProfileCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /me ───────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "me",
        description = "View your own profile.",
    )
    @is_registered()
    @defer(ephemeral=True)
    async def me(self, interaction: discord.Interaction) -> None:
        """View your own profile."""
        await self._show(interaction, interaction.user, is_self=True)

    # ── /profile ──────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "profile",
        description = "View a player's profile.",
    )
    @app_commands.describe(user="The player to view. Defaults to you.")
    @is_registered()
    @defer(ephemeral=True)
    async def profile(
        self,
        interaction: discord.Interaction,
        user:        discord.User | None = None,
    ) -> None:
        """
        View a player's profile, or your own when no player is given.
        """
        target  = user if user is not None else interaction.user
        is_self = target.id == interaction.user.id

        await self._show(interaction, target, is_self=is_self)

    # ── Context Menu ──────────────────────────────────────────────────────────

    @is_registered()
    @defer(ephemeral=True)
    @requires_extension(__name__)
    async def view_profile(
        self,
        interaction: discord.Interaction,
        user:        discord.Member | discord.User,
    ) -> None:
        """
        Show a player's profile, from the user context menu.

        Not a command. `build_profile_menu` wraps this in an
        `app_commands.ContextMenu`, which reads the checks these
        decorators leave on the function.

        `requires_extension` is innermost, so it runs first: the
        checks run in the order they were appended, and a refusal
        from a disabled extension should not cost a deferral. That
        also puts the guards in the same order a slash command gets
        them, where the cog's `interaction_check` runs ahead of
        `@defer`.
        """
        is_self = user.id == interaction.user.id
        await self._show(interaction, user, is_self=is_self)

    # ── Entry From Other Extensions ───────────────────────────────────────────

    async def open_profile(
        self,
        interaction: discord.Interaction,
        target:      discord.User | discord.Member,
        *,
        is_self:     bool,
    ) -> None:
        """
        Put a profile on screen, from outside this extension.

        The return leg of `ProfileSection`: a feature the hub sent a
        player into resolves this cog by name through `bot.get_cog` and
        calls this to send them back, so the dependency still runs one
        way and neither package imports the other.

        Renders over the message the interaction came from rather than
        as a second reply, because every caller is a Back button and
        the page it leaves would otherwise stay on screen carrying live
        controls. The interaction must therefore be unanswered.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, by editing the message it came from.
        target : `discord.User` | `discord.Member`
            The player the profile is about.
        is_self : `bool`
            Whether the viewer is that player.
        """
        await self._show(
            interaction,
            target,
            is_self  = is_self,
            in_place = True,
        )

    # ── Rendering ─────────────────────────────────────────────────────────────

    async def _show(
        self,
        interaction: discord.Interaction,
        target:      discord.User | discord.Member,
        *,
        is_self:     bool,
        in_place:    bool = False,
    ) -> None:
        """
        Load the target's profile and answer the interaction with it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer. Already deferred, unless
            `in_place`.
        target : `discord.User` | `discord.Member`
            The player the profile is about.
        is_self : `bool`
            Whether the target is the invoker, which decides the
            wording rather than the content.
        in_place : `bool`
            Whether to edit the message the interaction came from
            instead of replying.
        """
        player_id = target.id
        viewer_id = interaction.user.id
        profile   = await self._load(player_id, visited_by=viewer_id)
        icons     = self._bot.icons

        if not profile.is_available:
            await self._answer(
                interaction,
                ProfileUnavailableEmbed(icons, target),
                in_place = in_place,
            )
            return

        # Read per render rather than held: admin tooling rebuilds the
        # catalog at runtime, and a stored count would keep reporting
        # completion against the catalog as it was when this extension
        # loaded.
        async with self._bot.api.content() as content:
            catalog_cards = len(content.catalog.card_list)

        embed = ProfileEmbed(
            icons,
            profile,
            target,
            currencies    = self._config.currencies,
            catalog_cards = catalog_cards,
            achievements  = await self._load_achievements(player_id),
            is_self       = is_self,
        )
        view = ProfileView(
            self._bot,
            target_id = player_id,
            is_self   = is_self,
            sections  = self._config.sections,
        )

        # A profile with no section to navigate to is sent as a bare
        # embed, exactly as it was before the hub existed. That is
        # what makes `sections` safe to ship ahead of the features
        # that fill it.
        await self._answer(
            interaction,
            embed,
            None if view.is_empty else view,
            in_place = in_place,
        )

    @staticmethod
    async def _answer(
        interaction: discord.Interaction,
        embed:       discord.Embed,
        view:        ProfileView | None = None,
        *,
        in_place:    bool,
    ) -> None:
        """
        Send a rendered profile, or edit one over the message asking
        for it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        embed : `discord.Embed`
            The profile to show.
        view : `ProfileView` | `None`
            The navigation row, or None for a profile with nothing to
            navigate to. An edit clears the components it finds; a
            reply carries none.
        in_place : `bool`
            Whether to edit rather than reply.
        """
        if in_place:
            await interaction.response.edit_message(embed=embed, view=view)
            return

        await respond(interaction, embed=embed, view=view)

    async def _load(
        self,
        player_id:  PlayerID,
        *,
        visited_by: PlayerID,
    ) -> PlayerProfile:
        """
        Read one player's profile over its own session.

        The session commits, so the visit the service records on a view
        of somebody else's profile is kept.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read.
        visited_by : `PlayerID`
            Who is looking, counted as today's visitor unless they are
            the owner.

        Returns
        -------
        `PlayerProfile`
            The target's profile, available or not.
        """
        async with self._bot.api.profiles() as service:
            return await service.load(player_id, visited_by=visited_by)

    async def _load_achievements(
        self,
        player_id: PlayerID,
        /,
    ) -> tuple[int, int] | None:
        """
        Read how many achievements a player holds, of how many.

        A second session on top of the profile read, rather than a
        field on `PlayerProfile`: the count is the only thing a
        profile wants, `AchievementService.load` already assembles it,
        and threading the definition index through `ProfileService`
        would put the whole achievements config behind a read that is
        about a player's standing.

        Only the two figures come back. The board itself carries every
        entry the owner may see, hints included, and a profile is
        read by anybody, so the narrowing happens here rather than in
        the embed.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID whose standing is read.

        Returns
        -------
        `tuple[int, int]` | `None`
            Earned and total, counting visible definitions only, or
            None when there is nothing to report. A switched-off
            feature loads an empty board, which is the same answer as
            a file with no definitions in it, and neither is a figure
            worth a line.
        """
        async with self._bot.api.achievements() as service:
            board = await service.load(player_id)

        if board.total <= 0:
            return None

        return board.earned, board.total

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        Also the context menu's handler, attached by
        `build_profile_menu`, so a refusal reads the same whichever
        entry point was used. `bot.handler` carries the rest of it,
        including why an error this cog does not recognise still has to
        be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
