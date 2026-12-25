from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    PaymentReceivedEmbed,
    UnexpectedErrorEmbed,
    resolve_error_embed,
    PaymentSentEmbed,
)
from bot.checks import (
    is_registered,
    defer,
)
from bot.utils import respond

from api.accounts import AccountStatusError
from api.payments import (
    PaymentsService,
    PaymentError,
)
from bot.ui import (
    PaymentModal,
    parse_amount,
)

from bot.ui import TransactionsView

if TYPE_CHECKING:
    from lib.enums import Currency
    from bot.client import BotClient
    from api.payments import (
        TransferResult,
    )
    from bot.ui.modals.payments import SubmitCallback
    from .config import PaymentsCogConfig


__all__ = (
    "COG_NAME",
    "PaymentsCommands",
)


LOG = logging.getLogger(__name__)


# The cog's registered name, which is how the profile and the admin
# switch reach this extension without importing it. Copying
# `wishlist.commands.COG_NAME`: a constant rather than a literal at
# each call site, so a rename is one edit and the tests assert it.
COG_NAME = "payments"


class PaymentsCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "Send currency to another player",
):
    """
    Commands for moving currency between players, and for reading back
    what moved.

    Commands
    --------
    `/pay [user]`
    `/transactions`

    Why the amount is on a modal
    ----------------------------
    The command takes the recipient and nothing else. A currency and an
    amount typed as command options are typed in public, in a line
    Discord shows while it is being written, and the figure is the part
    a player most wants to get right. The modal also carries the
    configured range in its own description, and offers only the
    currencies config allows, neither of which a decorator resolved at
    class definition can do.

    The command therefore does not defer. An interaction that has been
    deferred cannot be answered with a modal, which also means the form
    has to be sent inside Discord's three second window: `is_registered`
    is the only read before it, and it is usually answered from the
    accounts status cache.

    Every guard is about the invoker, except one
    --------------------------------------------
    `is_registered` resolves `interaction.user`, so an unregistered
    player cannot open the form. Whether the *recipient* can receive is
    a property of the recipient, answered inside `PaymentsService` which
    also re-checks the sender, because a ban landing between this check
    and the write must still stop it.

    Nothing is checked twice to spare a player the form
    ---------------------------------------------------
    Paying yourself and a spam window could both be refused before the
    modal opens. They are not: `PaymentsService` is the one place a payment
    is judged, and a second copy of either check here would be a second
    thing to keep in step with it. A refused submit costs the player
    one dismissed form.

    Two resolvers, in order
    -----------------------
    A refusal is caught in the submit handler and offered to this
    extension's resolver first, then to the accounts one.
    `PaymentsService.transfer` raises from both families: its own refusals,
    and an `AccountStatusError` about the sender whose embeds accounts
    already owns.

    `/transactions` defers, `/pay` cannot
    -------------------------------------
    The one command here that answers with a modal is the one that
    cannot be deferred. `/transactions` answers with an embed after a
    read, so it defers like every other listing command in the project
    and its refusals go through `cog_app_command_error`.

    The receipt is sent last
    ------------------------
    A transfer's sender is answered before the recipient's DM is
    attempted, because the DM is a request to Discord that the sender
    should not wait on. It is also sent after the session has
    committed, so a receipt never describes currency that rolled back.
    A player with closed DMs costs a debug line and nothing else: the
    payment happened, and the sender is told it did.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: PaymentsCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /pay ──────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "pay",
        description = "Send currency to another player.",
    )
    @app_commands.describe(user="The player to pay.")
    @is_registered()
    async def pay(
        self,
        interaction: discord.Interaction,
        user:        discord.User,
    ) -> None:
        """
        Open the payment form for one player.
        """
        config = self._config

        modal = PaymentModal(
            icons        = self._bot.icons,
            recipient    = user,
            transferable = config.transferable,
            bounds       = (config.min_amount, config.max_amount),
            on_submit    = self._submit_for(user),
        )
        await interaction.response.send_modal(modal)

    # ── /transactions ─────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "transactions",
        description = "Review the payments you have sent and received.",
    )
    @app_commands.checks.cooldown(1, 5.0)
    @is_registered()
    @defer(ephemeral=True)
    async def transactions(self, interaction: discord.Interaction) -> None:
        """
        Open the invoker's own transaction history.

        Takes no target. A player's payments are theirs to read, the
        same way their balances and their binder are, so there is no
        parameter here for naming somebody else.

        The whole window is read once and handed to the view, which
        pages it without going back to the database.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The invocation to answer. Already deferred.
        """
        user = interaction.user

        async with self._bot.api.payments() as service:
            entries = await service.load_history(user.id)

        LOG.debug(
            "User %s (%s) opened %d transaction(s)",
            user.name,
            user.id,
            len(entries),
        )

        view = TransactionsView(self._bot.icons, user, entries)
        await view.show_page(interaction)

    # ── Submit ────────────────────────────────────────────────────────────────

    def _submit_for(self, recipient: discord.User) -> SubmitCallback:
        """
        Bind a recipient to the modal's submit handler.

        The form reports a currency and an amount and nothing about who
        they are for, so the player named on the command is captured
        here rather than put on the form for them to retype.

        Parameters
        ----------
        recipient : `discord.User`
            The player being paid.

        Returns
        -------
        `SubmitCallback`
            The coroutine function the modal calls on submit.
        """
        async def submit(
            interaction: discord.Interaction,
            currency:    Currency,
            typed:       str,
        ) -> None:
            await self._submit(interaction, recipient, currency, typed)

        return submit

    async def _submit(
        self,
        interaction: discord.Interaction,
        recipient:   discord.User,
        currency:    Currency,
        typed:       str,
    ) -> None:
        """
        Parse the form, move the currency, and report it to both
        players.

        The recipient's receipt setting is read inside the same session
        as the transfer, so the DM that follows describes currency that
        committed. See the class docstring for why it is sent after the
        sender has been answered.

        Everything is caught here rather than raised past the modal.
        `Modal.on_error` only logs, so an exception leaving this method
        would leave the player looking at "thinking..." until the token
        expired. Parsing sits inside the same `try` for that reason, and
        so does the unexpected case: this is the submit's whole error
        handler, the way `cog_app_command_error` is the command's.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submit to answer.
        recipient : `discord.User`
            The player being paid.
        currency : `Currency`
            The currency picked on the form.
        typed : `str`
            The amount as the player typed it.
        """
        sender = interaction.user
        icons  = self._bot.icons

        await interaction.response.defer(ephemeral=True)

        try:
            amount = parse_amount(typed)
            async with self._bot.api.payments() as service:
                result = await service.transfer(
                    sender.id,
                    recipient.id,
                    currency = currency,
                    amount   = amount,
                )
                receipted = await service.wants_receipt(recipient.id)
        except (PaymentError, AccountStatusError) as error:
            # Resolved here rather than left to
            # `cog_app_command_error`, which a modal never reaches, and
            # which has no recipient to word a refusal about.
            embed = resolve_error_embed(
                error,
                icons,
                sender,
                recipient = recipient,
            )

            if embed is None:
                LOG.exception(
                    "Unresolved pay refusal: %s",
                    type(error).__name__,
                    exc_info = error,
                )
                embed = UnexpectedErrorEmbed(icons)

            await respond(interaction, embed=embed)
            return
        except Exception:
            # The session is already rolled back, so nothing moved.
            LOG.exception(
                "Unexpected error paying %s, from %s (%s)",
                recipient.id,
                sender.name,
                sender.id,
            )
            await respond(interaction, embed=UnexpectedErrorEmbed(self._bot.icons))
            return

        await respond(
            interaction,
            embed = PaymentSentEmbed(icons, recipient, result),
        )

        if receipted:
            await self._send_receipt(sender, recipient, result)

    # ── Receipts ──────────────────────────────────────────────────────────────

    async def _send_receipt(
        self,
        sender:    discord.User | discord.Member,
        recipient: discord.User,
        result:    TransferResult,
    ) -> None:
        """
        DM the recipient what they were just paid.

        Called only for a recipient whose `PAYMENT_RECEIPTS` setting is
        on, and only once the transfer has committed.

        A closed DM is the ordinary case for a player who has never
        messaged the bot, so it is logged and dropped rather than
        reported. The payment stands either way, and the sender has
        already been told it went through.

        Parameters
        ----------
        sender : `discord.User` | `discord.Member`
            The player who paid, named on the receipt.
        recipient : `discord.User`
            The player being paid, and the DM's destination.
        result : `TransferResult`
            What moved, and the recipient's resulting balance.
        """
        icons = self._bot.icons
        embed = PaymentReceivedEmbed(icons, sender, result)

        try:
            await recipient.send(embed=embed)
        except discord.HTTPException:
            LOG.debug(
                "Could not DM a receipt to %s (%s).",
                recipient.name,
                recipient.id,
            )

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        No recipient is passed. Only the command reaches here, and the
        command opens a form: every refusal that names the other player
        is raised by the submit, which answers itself.
        """
        await handle_command_error(interaction, error, self._bot.icons)
