from __future__ import annotations
from typing import TYPE_CHECKING
from functools import partial

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    resolve_error_embed,
    BinderEmptyEmbed,
)
from bot.checks import (
    requires_extension,
    resolve_status,
    is_registered,
    status_error,
    defer,
)
from bot.utils import respond
from bot.ui import ProfileEntry

from api.accounts import AccountStatus
from lib.enums import Setting

from bot.ui import BinderView

if TYPE_CHECKING:
    from lib.types import PlayerID
    from bot.client import BotClient
    from .config import BinderCogConfig


__all__ = (
    "COG_NAME",
    "BinderCommands",
)


# The cog's registered name, which is how the profile reaches this
# extension without importing it. Copying `wishlist.commands.COG_NAME`:
# a constant rather than a literal at each call site, so a rename is
# one edit and the suite asserts it.
COG_NAME = "binder"

# The grading extension's registered name, which is how a copy page
# gets its Grade option without this package importing it. The first
# handle this cog holds rather than satisfies: it contributes
# `profile_entry` to the profile and hosts grading's control here.
GRADING_COG = "grading"


class BinderCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "The cards a player owns",
):
    """
    The `/binder` command, and the menu that opens somebody else's.

    Commands
    --------
    `/binder`

    Context Menus
    -------------
    `View Cards`

    No parameters
    -------------
    There were three — `series`, `expansion` and `card` — each with its
    own catalog autocomplete, each optional, and none of them exclusive
    in Discord's model, so the cog resolved them most-specific-first
    under a precedence it had to invent. They opened one of four pages
    of a walk that no longer exists.

    What they were for is on the screen now. The table opens on every
    copy the player owns, and the scope select narrows it to a series or
    an expansion without a command, an ID or an autocomplete. A private
    ephemeral screen was never linkable anyway, which is the whole
    argument the catalog's per-level commands rest on.

    There is no summary command. The table's own header carries the
    cards and copies totals, and the completion figure once a scope is
    set.

    A binder reads, and only the owner's can be acted on
    ----------------------------------------------------
    `View Cards` opens the binder of whoever it was used on, so a
    collection is no longer private to its owner — every screen in it
    is a read, and the two controls that write are grading's and the
    copy page's Discard. Both are withheld on somebody else's binder:
    each handle is passed only when the target is the invoker, so the
    copy page comes back without them rather than refusing on the
    press.

    Three entry points, one renderer
    --------------------------------
    `/binder` resolves `interaction.user`; the menu resolves whoever it
    was used on, and the profile's option resolves whoever the profile
    belongs to. All three hand a target and an `is_self` to `_show`,
    the shape `WishlistCommands` uses for its four.

    The menu is built in `setup` and reaches this cog by two of its
    members: `view_cards` is its callback and `cog_app_command_error`
    is its error handler. Neither the cog's `interaction_check` nor its
    error handler apply to a menu on their own, which is why the
    callback carries `requires_extension` and why the handler is
    attached by hand. See `context_menu.py`.

    Every guard is about the invoker
    --------------------------------
    `is_registered` resolves `interaction.user` and nothing else, so an
    unregistered user cannot read anybody's binder, their own included.
    Whether the *target* has one to show is a property of the target,
    and `_show` answers it with `BinderEmptyEmbed`. There is no unlock
    guard, because the binder has none.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: BinderCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    @property
    def _enabled(self) -> bool:
        """
        Whether the extension's switch is currently on.

        Read live rather than captured, because the admin panel flips
        it on the loaded config at runtime.
        """
        return self._config.enabled

    # ── /binder ───────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "binder",
        description = "Browse the cards you own.",
    )
    @app_commands.checks.cooldown(1, 5.0)
    @is_registered()
    @defer(ephemeral=True)
    async def binder(self, interaction: discord.Interaction) -> None:
        """Browse every copy you own."""
        user = interaction.user
        await self._show(interaction, user, is_self=True)

    # ── Context Menu ──────────────────────────────────────────────────────────

    @is_registered()
    @defer(ephemeral=True)
    @requires_extension(__name__)
    async def view_cards(
        self,
        interaction: discord.Interaction,
        user:        discord.Member | discord.User,
    ) -> None:
        """
        Open a player's binder, from the user context menu.

        Not a command. `build_binder_menu` wraps this in an
        `app_commands.ContextMenu`, which reads the checks these
        decorators leave on the function.

        `requires_extension` is innermost, so it runs first: the checks
        run in the order they were appended, and a refusal from a
        disabled extension should not cost a deferral. That also puts
        the guards in the same order a slash command gets them, where
        the cog's `interaction_check` runs ahead of `@defer`.

        No cooldown, where `/binder` has one. The two menus already in
        the tree carry none either, and the work here is the same one
        read a menu is allowed anywhere else in the bot.
        """
        is_self = user.id == interaction.user.id
        await self._show(interaction, user, is_self=is_self)

    # ── Rendering ─────────────────────────────────────────────────────────────

    async def _show(
        self,
        interaction: discord.Interaction,
        target:      discord.Member | discord.User,
        *,
        is_self:     bool,
    ) -> None:
        """
        Load the target's collection and open the front page on it.

        The one renderer behind all three entry points. There is one
        depth to open at, so what is left is the read, the empty case,
        and the view.

        The grading handle is resolved here rather than held, which is
        what `CatalogCommands._view` does for the wishlist and for the
        same reason: a toggle or a late load takes effect on the next
        `/binder` instead of on the next restart. It is withheld
        entirely on somebody else's binder, so no control that writes
        is ever drawn against a copy the reader does not own.

        The discard handle follows that rule rather than the grading
        one's mechanism: it is a service provider and not a cog, so
        there is nothing to resolve by name and nothing that can fail
        to load. Withholding it on somebody else's binder is the whole
        of the decision.

        A target who is not `ACTIVE` reads as an empty binder rather
        than as a refusal, for the reason `ProfileUnavailableEmbed`
        states: nothing a player can run should tell them whether
        somebody else is unregistered, deleted or banned. A target who
        has closed their binder reads the same way, which puts their
        privacy under the same rule. Neither is read for the invoker's
        own binder: the status was resolved by `is_registered` on the
        way in, and the setting is about other players.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer. Already deferred.
        target : `discord.Member` | `discord.User`
            The player whose collection to open.
        is_self : `bool`
            Whether that player is the invoker.
        """
        owner     = None if is_self else target
        player_id = target.id

        if owner is not None:
            status = await resolve_status(self._bot, player_id)

            if status is not AccountStatus.ACTIVE:
                await self._say_empty(interaction, owner)
                return

            if not await self._shares_binder(player_id):
                await self._say_empty(interaction, owner)
                return

        async with self._bot.api.collection() as service:
            holdings = await service.load(player_id)

        if holdings.is_empty:
            await self._say_empty(interaction, owner)
            return

        view = BinderView(
            player_id = player_id,
            icons     = self._bot.icons,
            service   = self._bot.api.collection,
            holdings  = holdings,
            grading   = self._bot.get_cog(GRADING_COG) if is_self else None,
            discards  = self._bot.api.draw if is_self else None,
        )

        await view.open(interaction)

    async def _shares_binder(self, player_id: PlayerID) -> bool:
        """
        Whether this player lets another one browse their binder.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID the binder belongs to, never the reader's.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have made
            none.
        """
        async with self._bot.api.settings() as service:
            return await service.is_enabled(player_id, Setting.PUBLIC_BINDER)

    async def _say_empty(
        self,
        interaction: discord.Interaction,
        owner:       discord.Member | discord.User | None = None,
    ) -> None:
        """
        Answer with the empty-binder embed, with no view attached.

        Two cases, worded apart by whose binder it is and otherwise
        identical. There is no ID to mistype and no scope to be empty,
        because the scope select only ever offers what the player
        holds.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        owner : `discord.Member` | `discord.User` | `None`
            The player whose binder is empty, or None for the
            invoker's own.
        """
        await respond(
            interaction,
            embed = BinderEmptyEmbed(self._bot.icons, owner),
        )

    # ── Components For Other Extensions ───────────────────────────────────────

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        The binder's option on a profile, or None.

        Satisfies `ProfileSection` structurally; this package never
        imports the profile to say so.

        Returns an option whoever the profile belongs to, copying the
        wishlist: every screen in a binder is a read, and `View Cards`
        already opens somebody else's from the user menu. `is_self`
        only decides the wording.

        The target is closed over rather than read from the pick. A
        profile can be somebody else's, the option has to open their
        binder rather than the viewer's, and `ProfileEntry` hands back
        the interaction alone.

        Parameters
        ----------
        target_id : `PlayerID`
            The player whose profile is being rendered, and whose
            binder the option opens.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `ProfileEntry` | `None`
            The option, or None while the extension is switched off.
        """
        if not self._enabled:
            return None

        whose = "you own" if is_self else "they own"

        return ProfileEntry(
            label    = "Binder",
            summary  = f"Browse the copies {whose}",
            icon     = "book_image",
            on_click = partial(self._open_from_profile, target_id=target_id),
        )

    async def _open_from_profile(
        self,
        interaction: discord.Interaction,
        target_id:   PlayerID,
    ) -> None:
        """
        Open the profile target's binder, from the profile.

        A third entry point onto `_show`, which is why the account
        guard is repeated here: a component carries no check
        decorators, and the profile's own `is_registered` gated the
        profile rather than this. The guard is about the invoker, as
        every binder guard is; whether the *target* has anything to
        show is `_show`'s answer.

        No unlock guard, because the binder has none. See the
        extension's README.

        Deferred before anything else, for two reasons. The status read
        can reach the database, and Discord allows three seconds for a
        first response. And `show_page` picks `followup.send` over
        `edit_message` from whether the interaction has been responded
        to, so deferring is what opens the binder as its own ephemeral
        message instead of replacing the profile the select sits on.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        target_id : `PlayerID`
            The player whose binder to open.
        """
        await interaction.response.defer(ephemeral=True)

        user   = interaction.user
        status = await resolve_status(self._bot, user.id)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, self._bot.icons, user)
            await respond(interaction, embed=embed)
            return

        is_self = int(target_id) == user.id
        target  = user if is_self else await self._resolve_user(target_id)

        await self._show(interaction, target, is_self=is_self)

    async def _resolve_user(
        self,
        player_id: PlayerID,
    ) -> discord.Member | discord.User:
        """
        Fetch the Discord user behind an ID, for the embed's name and
        avatar.

        The profile option carries an ID rather than a user object,
        because `ProfileSection` is one signature for every feature and
        an ID is the least any of them needs.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to resolve.

        Returns
        -------
        `discord.Member` | `discord.User`
            The user, from the client's cache where possible.
        """
        bot = self._bot
        return bot.get_user(int(player_id)) or await bot.fetch_user(
            int(player_id)
        )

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
