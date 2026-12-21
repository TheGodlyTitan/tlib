from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.embeds import resolve_error_embed
from bot.features import ExtensionGate
from bot.checks import (
    resolve_status,
    is_registered,
    status_error,
    defer,
)
from bot.utils import respond
from bot.ui import (
    ProfileEntry,
    SettingsView,
)
from bot.ui.config import UIConfig

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from lib.types import PlayerID
    from bot.client import BotClient
    from api.settings import PlayerSettings
    from api.settings import SettingsAPIConfig
    from .config import SettingsCogConfig


__all__ = (
    "COG_NAME",
    "SettingsCommands",
)


LOG = logging.getLogger(__name__)


# The cog's registered name, which is how the profile reaches this
# extension without importing it. Copying `leveling.commands.COG_NAME`:
# a constant rather than a literal at each call site, so a rename is
# one edit and the tests assert it.
COG_NAME = "settings"

# The profile's registered name, which is how the menu's Back button
# returns to it without importing it. The reverse of the handle the
# profile holds on this cog to ask it for `profile_entry`.
PROFILE_COG = "profile"

# The accounts extension's registered name, which is how Delete
# Account reaches the lifecycle that owns deleting. Copying the handle
# the wishlist holds on the catalog: the account embeds, the
# confirmation modal and the config switch all stay in the extension
# whose business they are.
ACCOUNTS_COG = "accounts"


class SettingsCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "Change how the game treats you",
):
    """
    The command for changing your own settings.

    Commands
    --------
    `/settings`

    Why there is no target
    ----------------------
    `/settings` takes no user and the profile button carries none. A
    player's settings are theirs alone, not merely private to read but
    impossible to write from anywhere else, and the way that is
    enforced is that no code path here can be handed somebody else's
    ID. A `user` parameter guarded by an `is_self` branch would be one
    `or` away from letting a player edit another's preferences, and a
    context menu is aimed at another player by definition, which is
    why this extension has none.

    Deleting an account is the accounts extension's
    -----------------------------------------------
    The menu carries the Delete Account button because this is where a
    player manages their own account, but the click is handed to
    `accounts` through `bot.get_cog`. Nothing here knows how to delete
    anything, which is what keeps one confirmation, one set of embeds
    and one config switch behind the action however it is reached.

    Settings apply without this extension
    -------------------------------------
    The rows live in `player_settings` and the reads go through
    `SettingRepository`, which the consuming extensions use directly.
    So switching this extension off stops a player *changing* a
    setting; it does not stop one applying. That is the intended
    behaviour: a menu is a feature, a preference is not.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: SettingsCogConfig,
        pages:  SettingsAPIConfig,
        ui:     UIConfig | None = None,
    ) -> None:
        self._bot    = bot
        self._config = config
        self._pages  = pages
        self._ui     = ui

    # ── /settings ─────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "settings",
        description = "View and change your own settings.",
    )
    @is_registered()
    @defer(ephemeral=True)
    async def settings(self, interaction: discord.Interaction) -> None:
        """View and change your own settings."""
        await self._show(interaction)

    # ── Profile Section ───────────────────────────────────────────────────────

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        Return the settings menu's option for one profile, or None.

        Satisfies `ProfileSection` structurally; this package never
        imports the profile to say so.

        Returns nothing on somebody else's profile. `ProfileSection`
        names this extension as the reason `is_self` is passed at all,
        and this is that refusal: every control behind the option
        writes, and nobody edits settings that are not theirs.

        Parameters
        ----------
        target_id : `PlayerID`
            The player whose profile is being rendered. Unused: the
            menu is always the viewer's own, so there is no target to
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
            label    = "Settings",
            summary  = "Change your preferences and notifications",
            icon     = "settings",
            on_click = self._open_from_profile,
        )

    async def _open_from_profile(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Show the viewer their settings, from the profile's button.

        A second entry point onto `_show`, which is why the account
        guard is repeated here: a button carries no check decorators,
        and the profile's own `is_registered` gated the profile rather
        than this. Copying `leveling`' button path, for the same reason.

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
        Load the invoker's settings and answer with the menu.

        Reached from the command, which `@defer` has already deferred,
        and from the profile button, which nothing has. Deferring here
        covers the second: `show_page` only ever edits, so an
        ephemeral deferral is what opens the menu beside the profile
        rather than over it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        user   = interaction.user
        values = await self._load(user.id)

        view = SettingsView(
            self._bot.api.settings,
            self._bot.icons,
            self._pages,
            values,
            user,
            self._back_to_profile,
            self._delete_account,
            ui_config=self._ui,
        )

        await view.show_page(interaction)

    async def _load(self, player_id: PlayerID) -> PlayerSettings:
        """
        Read one player's settings over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read, always the invoker's own.

        Returns
        -------
        `PlayerSettings`
            Every setting resolved for them.
        """
        async with self._bot.api.settings() as service:
            return await service.load(player_id)

    # ── Controls ──────────────────────────────────────────────────────────────

    async def _back_to_profile(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Reopen the viewer's profile, from the menu's Back button.

        Resolves the profile by cog name rather than importing it, the
        same way the wishlist's own Back button does, and goes to the
        viewer's own profile: this menu is only ever sent to its owner.

        A profile that is not loaded leaves the menu on screen rather
        than failing the click, so the only cost of Back without a
        profile behind it is that it does nothing.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, with the profile in place of this
            menu.
        """
        profile = self._bot.get_cog(PROFILE_COG)

        if profile is None:
            LOG.debug("Profile cog unavailable; staying on the settings menu")
            await interaction.response.defer()
            return

        await profile.open_profile(
            interaction,
            interaction.user,
            is_self = True,
        )

    async def _delete_account(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Hand the click to the accounts extension, which does the rest.

        The button is here; the confirmation, the guards and the
        deleting are all `accounts`'. An accounts cog that is not
        loaded leaves the menu alone, the same way Back does without a
        profile — there is nothing this extension could delete on its
        own, and a refusal it invented would be a second answer to the
        question that extension already answers.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, with the confirmation modal.
        """
        accounts = self._bot.get_cog(ACCOUNTS_COG)

        if accounts is None:
            LOG.debug("Accounts cog unavailable; cannot offer deletion")
            await interaction.response.defer()
            return

        await accounts.open_delete(interaction)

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
