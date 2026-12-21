from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from functools import partial
import logging

from discord.ext import commands, tasks
from discord import app_commands, ui
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.embeds import (
    GradingSubmittedEmbed,
    GradingReadyEmbed,
    resolve_error_embed,
)
from bot.checks import (
    requires_unlock,
    resolve_status,
    is_registered,
    status_error,
    check_unlock,
    defer,
)
from bot.utils import respond
from bot.ui import (
    ConfirmSubmitModal,
    GradeCopySelect,
    GradingView,
)

from api.accounts import AccountStatus
from api.grading import GradingError

from lib.enums import (
    CopyState,
    Setting,
    Unlock,
)

if TYPE_CHECKING:
    from bot.client import BotClient
    from bot.ui import (
        ButtonCallback,
        SubmitRequest,
    )
    from api.grading import (
        GradingBoard,
        GradingSlot,
    )
    from api.collection import CopyHolding
    from lib.types import PlayerID
    from .config import GradingCogConfig


__all__ = (
    "COG_NAME",
    "GradingCommands",
)


LOG = logging.getLogger(__name__)


# The cog's registered name. A constant rather than a literal at each
# call site, the way `draw.cooldown.COG_NAME` is, so a rename is one
# edit and the tests assert it. Version 1.3.0's binder control reaches
# this extension by it.
COG_NAME = "grading"


class GradingCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "Have a card appraised and sealed at a grade",
):
    """
    The command that opens a player's grading board, and the control
    the binder puts on a copy.

    Commands
    --------
    `/grading`

    One entry point, and it is the player's own
    -------------------------------------------
    No `user` parameter and no context menu. A board is a list of
    what somebody paid for and what it is about to score, which is
    not a thing another player reads — unlike a wishlist, where
    reading somebody else's is the point of the feature. The view
    carries the invoker's ID and never takes a target.

    Two ways to send a card, and only one of them opens a screen
    -----------------------------------------------------------
    `/grading`'s own modal takes a tag as free text, which is the only
    path for a player who is not in the binder. `copy_items` is the
    other: the binder renders the select, the copy is already
    resolved, and the confirmation is a modal rather than a screen, so
    a player looking at a card sends it without leaving the page.
    Neither extension imports the other — the binder declares the
    protocol and reaches this cog by name.

    Every guard is about the invoker
    --------------------------------
    `is_registered` resolves `interaction.user`, and
    `requires_unlock` resolves the same user against the level
    `leveling.yml` puts `card_grading` at. Both run ahead of
    `@defer`, in the order `wishlist` uses, so a refusal from a gate
    does not cost a deferral.

    The select repeats both by hand, because a component carries no
    check decorators and the extension switch `ExtensionGate` answers
    for a command has to be asked for directly.

    One task, and it only sends DMs
    -------------------------------
    A finished wait is `finishes_at` having passed rather than an
    event, so nothing has to run for a slot to become claimable and
    the board renders the same whether the sweep has fired or not.
    `_announce_finished` exists only to tell a player who asked to be
    told, and `GradingService.take_ready` hands each submission over
    once.

    The service decides what is gradeable
    -------------------------------------
    This cog reads one board and opens one view. Whether a tag names
    a copy the player may grade, what it costs, how long it takes and
    what it rolls are all `GradingService`'s, which is why there is
    nothing here between the command and the screen.
    """

    SWEEP_SECONDS: ClassVar[float] = 60.0
    """Seconds between sweeps for waits that have finished."""

    SUBMITTED_DELETE_AFTER: ClassVar[float] = 10.0
    """Seconds before the submission receipt is deleted."""

    def __init__(
        self,
        bot:    BotClient,
        config: GradingCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def cog_load(self) -> None:
        """Start the sweep."""
        self._announce_finished.start()

    async def cog_unload(self) -> None:
        """
        Stop the sweep.

        `cancel` rather than `stop`: there is nothing buffered to
        write, so a firing cut off mid-sweep loses at most the
        messages for rows it had already stamped.
        """
        self._announce_finished.cancel()

    @property
    def _enabled(self) -> bool:
        """
        Whether the extension's switch is currently on.

        Read live rather than captured, because the admin panel flips
        it on the loaded config at runtime. `ExtensionGate` asks this
        for every command; `copy_items` is not a command, so it asks
        here.
        """
        return self._config.enabled

    # ── /grading ──────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "grading",
        description = "Send a card to be graded, or claim one back.",
    )
    @requires_unlock(Unlock.CARD_GRADING)
    @is_registered()
    @defer(ephemeral=True)
    async def grading(self, interaction: discord.Interaction) -> None:
        """
        Open your grading board.
        """
        user  = interaction.user
        board = await self._load(user.id)

        LOG.debug(
            "User %s (%s) opened grading: %d of %d slots in use.",
            user.name,
            user.id,
            board.live,
            board.capacity,
        )

        view = GradingView(
            user.id,
            self._bot.icons,
            self._bot.api.grading,
            board,
        )
        await view.open(interaction)

    # ── Components For Other Extensions ───────────────────────────────────────

    def copy_items(
        self,
        holding:      CopyHolding,
        on_submitted: ButtonCallback,
    ) -> list[ui.Item]:
        """
        The grading control for one owned copy, or nothing.

        What `CopyPage.build_items` extends its list with. The binder
        holds the handle and calls this; it does not know the label,
        the icon, the cost, the state rule or the unlock, all of which
        stay here where one suite covers them.

        A select rather than a button, for the reason
        `GradeCopySelect` states: the copy page's row is the binder's
        navigation, and the next action on a copy should be one more
        option rather than one more button on a row that holds five.

        Reads nothing, because a page builds its components
        synchronously. That is what decides which refusals can be
        answered by withholding the control and which have to wait for
        the pick: a graded copy and a committed one are facts the
        holding already carries, while a full board and a missing
        unlock are queries, so those two refuse on the pick instead.

        Returns nothing when the extension is switched off, when the
        copy already carries a grade, and when it is not `AVAILABLE` —
        a copy at the grader, in a trade or on the market is not
        submittable, and the copy page already says which it is. A
        copy nobody may grade gets no control rather than one that
        always refuses.

        Parameters
        ----------
        holding : `CopyHolding`
            The copy whose page is being built.
        on_submitted : `ButtonCallback`
            The host's redraw, called once a submission succeeds.
            Handed through to the pick rather than used here.

        Returns
        -------
        `list[ui.Item]`
            The control to add, or an empty list.
        """
        if not self._enabled:
            return []

        copy = holding.copy

        if copy.is_graded or copy.state is not CopyState.AVAILABLE:
            return []

        bot    = self._bot
        config = bot.app_config.api.grading
        costs  = config.costs
        rarity = holding.card.rarity

        # The redraw is bound here rather than carried by the control,
        # which keeps the control holding only what it draws.
        on_click = partial(
            self._open_confirm,
            on_submitted = on_submitted,
        )

        return [
            GradeCopySelect(
                icons    = bot.icons,
                holding  = holding,
                cost     = costs.resolve(rarity),
                currency = costs.currency.label,
                seconds  = config.durations.resolve(rarity),
                on_click = on_click,
            ),
        ]

    async def _open_confirm(
        self,
        interaction:  discord.Interaction,
        holding:      CopyHolding,
        *,
        on_submitted: ButtonCallback,
    ) -> None:
        """
        Gate the pick, then ask for the typed confirmation.

        Both guards are repeated here because a component carries no
        check decorators, and the binder's own `is_registered` gated
        the binder rather than this. The unlock runs second, for the
        reason `WishlistCommands._open_from_profile` states:
        `check_unlock` reads a progression and the reconcile inside
        that read has a foreign key an unregistered ID cannot satisfy.

        Both also run ahead of the modal, because a modal is a
        response to the interaction and a refusal sent after one has
        nowhere to go. They also run ahead of the setting below, so a
        player who turned the confirmation off is still gated on their
        account and their unlock rather than submitting past both.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The pick to answer. Not deferred — the modal is the
            response, and so is the submission that replaces it when
            `CONFIRM_GRADING` is off.
        holding : `CopyHolding`
            The copy the control was shown against.
        on_submitted : `ButtonCallback`
            The binder's redraw, passed on to the submission.
        """
        bot    = self._bot
        user   = interaction.user
        status = await resolve_status(bot, user.id)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, bot.icons, user)
            await respond(interaction, embed=embed)
            return

        if not await check_unlock(interaction, Unlock.CARD_GRADING):
            return

        config = bot.app_config.api.grading
        rarity = holding.card.rarity
        costs  = config.costs
        copy   = holding.copy

        if not await self._confirms_grading(user.id):
            # The word was never asked for, so it counts as typed.
            # `_submit` carries every refusal the modal path gets.
            await self._submit(
                interaction,
                (True, False),
                tag          = copy.tag,
                on_submitted = on_submitted,
            )
            return

        modal = ConfirmSubmitModal(
            on_submit = partial(
                self._submit,
                tag          = copy.tag,
                on_submitted = on_submitted,
            ),
            card_name = holding.card.name,
            cost      = costs.resolve(rarity),
            currency  = costs.currency.label,
            seconds   = config.durations.resolve(rarity),
        )
        await interaction.response.send_modal(modal)

    async def _submit(
        self,
        interaction:  discord.Interaction,
        request:      SubmitRequest,
        *,
        tag:          str,
        on_submitted: ButtonCallback,
    ) -> None:
        """
        Send the copy away, if the word was typed, and redraw the host.

        A near miss in the field is a no-op, not a refusal: the player
        declined, which is not an error. It still acknowledges the
        submission, because an unanswered modal reads as a failed
        interaction, and a bare `defer` on one leaves the binder
        exactly as it was for no query.

        The redraw comes before the receipt
        -----------------------------------
        `on_submitted` is the binder's `refresh`, which defers and then
        edits the original response — and for a modal sent from a
        component that is the message the component sat on. A receipt
        sent first would consume the response instead, leaving the
        edit pointing at the receipt and the binder still claiming the
        card is available. `GradingView._claim` orders it the same way.

        Every refusal is caught here rather than raised past the modal:
        `Modal.on_submit` does not reach the cog's error handler.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The modal submission to answer.
        request : `SubmitRequest`
            Whether the word matched, and whether the player ticked
            the confirmation off. The tick is honoured either way, so
            declining still stops the asking.
        tag : `str`
            The copy to send, as the select's holding named it. The
            service re-resolves it player-scoped, so a copy committed
            elsewhere between the render and the pick is refused
            there rather than acted on.
        on_submitted : `ButtonCallback`
            The binder's redraw.
        """
        confirmed, silence = request
        bot                = self._bot
        user               = interaction.user
        player_id          = user.id

        if silence:
            await self._stop_asking(player_id)

        if not confirmed:
            await interaction.response.defer()
            return

        try:
            async with bot.api.grading() as service:
                slot = await service.submit(player_id, tag)
        except GradingError as error:
            embed = resolve_error_embed(error, bot.icons, user)
            await respond(interaction, embed=embed)
            return

        LOG.debug(
            "User %s (%s) sent copy %s for grading from their binder.",
            user.name,
            player_id,
            tag,
        )

        await on_submitted(interaction)
        await respond(
            interaction,
            embed        = GradingSubmittedEmbed(bot.icons, slot),
            delete_after = self.SUBMITTED_DELETE_AFTER,
        )

    # ── Finished Waits ────────────────────────────────────────────────────────

    @tasks.loop(seconds=SWEEP_SECONDS)
    async def _announce_finished(self) -> None:
        """
        Tell every player whose card came back that it is claimable.

        One pass per interval, and it writes before it sends: the
        service stamps each row as announced as it hands it over, so a
        submission is announced once whatever becomes of the message.

        Sends nothing while the extension is switched off. The rows
        stay unstamped, so the announcements are still owed when it is
        switched back on.

        A firing that raises is logged and dropped rather than
        propagated, which is `JobRunner`'s rule and for the same
        reason: `tasks.loop` ends the task on an unhandled exception,
        and a sweep that stopped for one bad read would stay stopped
        until the next restart.
        """
        if not self._enabled:
            return

        try:
            async with self._bot.api.grading() as service:
                slots = await service.take_ready()

            for slot in slots:
                await self._announce(slot)
        except Exception:
            LOG.exception("The grading sweep raised, carrying on.")

    @_announce_finished.before_loop
    async def _before_announcing(self) -> None:
        """Hold the first sweep until the client can resolve a user."""
        await self._bot.wait_until_ready()

    async def _announce(self, slot: GradingSlot) -> None:
        """
        DM one player their card is back, or stop offering to.

        A closed DM is the one failure worth acting on: the player
        asked for a message the bot cannot deliver, so the setting
        goes off rather than the sweep retrying it on every card they
        ever grade. The board still says the card is ready.

        Every other HTTP failure is logged and dropped, the way a
        payment receipt is. The submission is already stamped, so
        nothing here can send it twice.

        Parameters
        ----------
        slot : `GradingSlot`
            The finished submission to announce. Its row names the
            player to DM.
        """
        bot       = self._bot
        player_id = slot.submission.player_id

        try:
            user  = await self._resolve_user(player_id)
            embed = GradingReadyEmbed(bot.icons, slot)
            await user.send(embed=embed)
        except discord.Forbidden:
            LOG.debug(
                "Player %s cannot be DMed: turning their grading "
                "notifications off.",
                player_id,
            )
            await self._stop_notifying(player_id)
        except discord.HTTPException:
            LOG.debug(
                "Could not tell player %s that copy %s is ready.",
                player_id,
                slot.tag,
            )

    async def _resolve_user(self, player_id: PlayerID) -> discord.User:
        """
        Return the user for a player ID, fetching one not in cache.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to resolve.

        Returns
        -------
        `discord.User`
            The resolved user.

        Raises
        ------
        `discord.NotFound`
            If no such account exists, which a deleted Discord
            account leaves behind.
        """
        bot  = self._bot
        user = bot.get_user(player_id)

        if user is not None:
            return user

        return await bot.fetch_user(player_id)

    async def _stop_notifying(self, player_id: PlayerID) -> None:
        """Turn this player's grading notifications off."""
        async with self._bot.api.settings() as service:
            await service.set_value(
                player_id, Setting.GRADING_NOTIFICATIONS, False,
            )

    # ── Loading ───────────────────────────────────────────────────────────────

    async def _confirms_grading(self, player_id: PlayerID) -> bool:
        """
        Whether this player wants to confirm before a card is sent.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have made
            none.
        """
        async with self._bot.api.settings() as service:
            return await service.is_enabled(player_id, Setting.CONFIRM_GRADING)

    async def _stop_asking(self, player_id: PlayerID) -> None:
        """Turn this player's grading confirmation off."""
        async with self._bot.api.settings() as service:
            await service.set_value(
                player_id, Setting.CONFIRM_GRADING, False,
            )

    async def _load(self, player_id: PlayerID) -> GradingBoard:
        """
        Read one player's board over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read.

        Returns
        -------
        `GradingBoard`
            Their board, full or empty.
        """
        async with self._bot.api.grading() as service:
            return await service.load(player_id)

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        `bot.handler` carries the rest of it, including why an error
        this cog does not recognise still has to be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
