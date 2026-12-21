from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    AccountRegisteredEmbed,
    DeletionCancelledEmbed,
    AccountRestoredEmbed,
    AccountDeletedEmbed,
    DeletionClosedEmbed,
    resolve_error_embed,
)
from bot.ui import DeleteAccountModal
from bot.checks import (
    resolve_status,
    status_error,
    has_status,
    defer,
)
from bot.utils import respond

from api.accounts import (
    RegistrationClosedError,
    RestorationClosedError,
    AccountStatus,
)

if TYPE_CHECKING:
    from api.accounts import (
        AccountsAPIConfig,
        StatusCache,
    )
    from bot.client import BotClient
    from .config import AccountsCogConfig


LOG = logging.getLogger(__name__)


class AccountCommands(
    ExtensionGate,
    commands.Cog,
    name        = "accounts",
    description = "Account lifecycle commands",
):
    """
    Commands for registering, restoring, and deleting a player account.

    Commands
    --------
    `/start`   - Register an account, or restore a deleted one.
    `/restore` - Restore a previously deleted account.

    Deletion is a button, not a command
    -----------------------------------
    `open_delete` is this cog's third player-facing entry point, and
    the settings menu's Delete Account button is the only thing that
    calls it. A command a player could reach without opening anything
    is the wrong shape for the one action that ends their collection;
    a button under their own settings is where they already go to
    change how the game treats them.

    Two guards per entry point, on purpose
    --------------------------------------
    Each command carries a `has_status` check for *who* may run it and a
    config check in its body for *whether it is open at all*. They are not
    redundant. The status check runs before the interaction is deferred and
    is per-player; the config check is global and belongs with the body so
    that flipping a switch mid-session takes effect on the next invocation
    without the check decorators having captured a stale value.

    `open_delete` carries both itself, since a button callback runs
    through no check decorators at all.

    The service is also asked to re-validate status in its own transaction.
    A check that passed a moment ago is not a guarantee — a ban issued, or
    a second `/start` raced, in between must still be refused, and the
    place that can refuse it atomically is the one holding the session.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: AccountsCogConfig,
        rules:  AccountsAPIConfig,
        cache:  StatusCache,
    ) -> None:
        self._bot    = bot
        self._config = config
        self._rules  = rules
        self._cache  = cache

        if self._rules.deletion.purge_mode:
            LOG.warning(
                "Purge mode is ENABLED — deletion will permanently and "
                "immediately delete accounts, bypassing the restore window."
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

    # ── /start ────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "start",
        description = "Register and begin your card collecting journey.",
    )
    @app_commands.checks.cooldown(1, 30.0)
    @has_status(AccountStatus.NONE, AccountStatus.DELETED)
    @defer(ephemeral=True)
    async def start(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Register a new account, or restore the player's soft-deleted one.

        A returning player should not have to learn a second command name
        to come back, so `/start` takes the restore path for a DELETED
        account and is `/restore` for them in every respect, config switch
        included. The status is re-read here rather than carried over from
        the check because only the body knows which of the two switches to
        consult; the read is a cache hit the check just populated.

        Raises the appropriate guard error if the branch it took is closed,
        or if the player already has an ACTIVE account.
        """
        user   = interaction.user
        status = await resolve_status(self._bot, user.id, cache=self._cache)

        if status is AccountStatus.DELETED:
            if not self._config.restoration.enabled:
                raise RestorationClosedError()
            embed = await self._restore_player(user)
        else:
            if not self._config.registration.enabled:
                raise RegistrationClosedError()
            embed = await self._register_player(user)

        await interaction.followup.send(
            embed     = embed,
            ephemeral = True,
        )

    async def _register_player(
        self,
        user: discord.User,
        /,
    ) -> AccountRegisteredEmbed:
        """
        Register the player and grant their starting balances, then build
        the success embed.

        The account starts on `ACCOUNT_TIMEZONE`'s own default; nothing
        here infers a zone for it.
        """
        balances = self._rules.registration.starting_balances

        async with self._bot.api.accounts() as service:
            await service.register(
                player_id         = user.id,
                starting_balances = balances,
            )

        return AccountRegisteredEmbed(
            username   = user.name,
            avatar_url = user.display_avatar.url,
            icons      = self._bot.icons,
        )

    # ── /restore ──────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "restore",
        description = "Restore a previously deleted account.",
    )
    @app_commands.checks.cooldown(1, 30.0)
    @has_status(AccountStatus.DELETED)
    @defer(ephemeral=True)
    async def restore(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Restore a soft-deleted account, or raise the appropriate guard
        error if the player has never registered or already has an ACTIVE
        account.
        """
        if not self._config.restoration.enabled:
            raise RestorationClosedError()

        user  = interaction.user
        embed = await self._restore_player(user)

        await interaction.followup.send(
            embed     = embed,
            ephemeral = True,
        )

    async def _restore_player(
        self,
        user: discord.User,
    ) -> AccountRestoredEmbed:
        """
        Restore the player's account, then build the success embed.
        """
        async with self._bot.api.accounts() as service:
            await service.restore(user.id)

        return AccountRestoredEmbed(
            username   = user.name,
            avatar_url = user.display_avatar.url,
            icons      = self._bot.icons,
        )

    # ── Deletion ──────────────────────────────────────────────────────────────

    async def open_delete(self, interaction: discord.Interaction) -> None:
        """
        Ask a player to confirm deleting their own account.

        Public for the settings menu, which resolves this cog by name
        rather than importing it, so the dependency still runs one way
        and neither package imports the other. The shape `profile`
        offers `open_profile` in, for the same reason.

        Both of the guards `/delete` carried are repeated here. A button
        callback runs through no check decorators, so the config switch
        and the player's own status are read in the body and refused
        with the embed any other refusal would have shown. The service
        re-validates status in its own transaction regardless.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, with the confirmation modal.
        """
        if not self._config.deletion.enabled:
            embed = DeletionClosedEmbed(self._bot.icons)
            await respond(interaction, embed=embed)
            return

        user   = interaction.user
        status = await resolve_status(self._bot, user.id, cache=self._cache)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, self._bot.icons, user)
            await respond(interaction, embed=embed)
            return

        await interaction.response.send_modal(
            DeleteAccountModal(
                self._on_confirm,
                permanent = self._rules.deletion.purge_mode,
            ),
        )

    async def _on_confirm(
        self,
        interaction: discord.Interaction,
        confirmed:   bool,
    ) -> None:
        """
        Delete the account, or report a confirmation that did not match.

        A confirmed deletion renders over the menu the button sat on and
        takes its components with it, because every control on that
        message now belongs to an account that no longer exists. A
        refusal is a separate reply, so the menu it did not act on stays
        where the player left it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The modal submission to answer.
        confirmed : `bool`
            Whether the typed word matched.
        """
        if not confirmed:
            embed = DeletionCancelledEmbed(self._bot.icons)
            await respond(interaction, embed=embed)
            return

        embed = await self._delete_player(interaction.user)

        await interaction.response.edit_message(embed=embed, view=None)

    async def _delete_player(
        self,
        user: discord.User,
    ) -> AccountDeletedEmbed:
        """
        Carry out a confirmed deletion — soft-delete, or permanent purge
        per `deletion.purge_mode` — then build the success embed.
        """
        purge_mode = self._rules.deletion.purge_mode

        async with self._bot.api.accounts() as service:
            if purge_mode:
                await service.purge(user.id)
            else:
                await service.unregister(user.id)

        LOG.info(
            "Player %s (%s) %s their account.",
            user.name,
            user.id,
            "purged" if purge_mode else "deleted",
        )

        return AccountDeletedEmbed(
            username       = user.name,
            avatar_url     = user.display_avatar.url,
            icons          = self._bot.icons,
            permanent      = purge_mode,
            retention_days = self._rules.auto_purge.retention_days,
        )
