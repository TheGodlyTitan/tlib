from __future__ import annotations
from typing import (
    TYPE_CHECKING, 
    ClassVar,
)
import logging

from bot.embeds import (
    GradingClaimEmbed,
    resolve_error_embed,
)
from bot.utils import respond

from api.grading import GradingError

from .base import PagedView

from ..pages.grading import (
    GradingHistoryPage,
    GradingConfirmPage,
    GradingGuidePage,
    GradingHomePage,
)
from ..modals.grading import (
    CancelGradingModal,
    SubmitCopyModal,
)
from ..types import GradingScreen

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from lib.types import PlayerID
    from api.grading import (
        PendingSubmission,
        GradingService,
        GradingBoard,
        GradingClaim,
        GradingSlot,
    )
    from ..pages.base import Page
    from ..selects.grading import SlotAction
    from ..types import (
        ServiceFactory,
        ItemCallback,
    )


__all__ = (
    "GradingView",
)


LOG = logging.getLogger(__name__)


class GradingView(PagedView):
    """
    Display a player's grading board and guide them through submission.

    The view maintains mutually exclusive screens, a submission quote,
    and a lazily loaded claim history. The history is cached until a
    claim invalidates it; board refreshes do not invalidate it.

    Each action creates its own database session through a session
    factory. The view is bound to its owning player and cannot act on
    another player's collection.
    """
    
    DEFAULT_VIEW_TIMEOUT: ClassVar[float] = 180.0
    """Seconds before the view times out due to inactivity."""
    
    CLAIMED_DELETE_AFTER: ClassVar[float] = 10.0
    """Seconds before the grade-claimed response is deleted."""
    
    def __init__(
        self,
        player_id: PlayerID,
        icons:     IconRegistry,
        service:   ServiceFactory[GradingService],
        board:     GradingBoard,
        *,
        timeout:   float = DEFAULT_VIEW_TIMEOUT,
    ) -> None:
        super().__init__(timeout=timeout)
        self._player_id = player_id
        self._icons     = icons
        self._service   = service
        self._board     = board

        # ── State ─────────────────────────────────────────────────────────────

        self._screen:  GradingScreen              = GradingScreen.HOME
        self._pending: PendingSubmission | None   = None
        self._stale:   bool                       = False
        self._page:    int                        = 0
        self._claims:  list[GradingClaim] | None  = None

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Resolve the page for the current screen.

        Returns
        -------
        `Page`
            The page to render. A `CONFIRM` screen with no quote on it
            is not a state any handler produces — `_pending` is set
            before the screen is — and it falls back to the board
            rather than rendering an absent quote. A `HISTORY` screen
            whose read has not happened is not one either, since
            `_load` runs before this does, and it renders as the
            empty history for the same reason.
        """
        pending = self._pending
        screen  = self._screen

        if screen is GradingScreen.GUIDE:
            return GradingGuidePage(self, self._icons)

        if screen is GradingScreen.HISTORY:
            return GradingHistoryPage(
                self,
                self._icons,
                self._claims or [],
                self._page,
            )

        if screen is GradingScreen.CONFIRM and pending is not None:
            return GradingConfirmPage(self, self._icons, pending)

        return GradingHomePage(self, self._icons, self._board)

    async def _load(self) -> None:
        """
        Fetch whatever the screen about to render has not got yet.

        Two reads, each guarded by the state that makes it necessary.
        The board is re-read when Refresh or a write set `_stale`;
        every other render is a pass over the board already held. The
        history is read when the screen is `HISTORY` and `_claims` is
        None, which is once per session unless a claim clears it, so a
        page turn inside the history finds it populated.

        Each read opens a session of its own and closes it again.
        """
        if self._stale:
            self._stale = False

            async with self._service() as service:
                self._board = await service.load(self._player_id)

        if self._screen is GradingScreen.HISTORY and self._claims is None:
            async with self._service() as service:
                self._claims = await service.load_history(self._player_id)

    # ── Entry ─────────────────────────────────────────────────────────────────

    async def open(self, interaction: discord.Interaction) -> None:
        """
        Open the board.

        Does not reload: the cog has just read it in order to open the
        view at all.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        LOG.debug("Player %s opened their grading board.", self._player_id)
        await self.show_page(interaction)

    async def refresh(self, interaction: discord.Interaction) -> None:
        """
        Re-read the board, so a slot that has finished says so.

        The only way this page becomes correct about a running slot:
        the countdown is a snapshot taken when the board was read, and
        nothing tells a view that a clock has passed.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._stale = True
        await self.show_page(interaction)

    async def go_home(self, interaction: discord.Interaction) -> None:
        """
        Return to the board, dropping whatever quote was taken.

        Clearing `_pending` is part of going back rather than a
        separate step: a quote is only meaningful on the screen that
        shows it, and one left behind would be re-rendered by the next
        `CONFIRM`. `_page` is reset for the same reason, since the
        board does not page.

        The claims themselves survive. They are a log of what already
        happened, so a trip to the board and back has nothing to
        invalidate, and the next visit renders without a query.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._screen  = GradingScreen.HOME
        self._pending = None
        self._page    = 0
        await self.show_page(interaction)

    async def go_guide(self, interaction: discord.Interaction) -> None:
        """
        Open the grade scale.

        Moves nothing but the screen. The guide reads no slot and no
        quote, so the board is still the one the player left and
        `go_home` puts them back on it, one Refresh behind reality the
        same as before they pressed.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        """
        self._screen = GradingScreen.GUIDE
        self._page   = 0
        await self.show_page(interaction)

    async def go_history(self, interaction: discord.Interaction) -> None:
        """
        Open the log of what this player has had graded.

        The read happens in `_load`, after the interaction has been
        answered, so a long history does not spend the three seconds
        Discord allows for a response. It happens once: a second visit
        in the same session renders the list already held.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        """
        self._screen = GradingScreen.HISTORY
        self._page   = 0
        await self.show_page(interaction)

    async def set_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """
        Turn to a page of the history and redraw.

        No query. The claims were read when the screen opened, and a
        page turn slices what is in memory.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The control press to answer.
        page : `int`
            Zero-based target page, already bounded by the control
            that asked for it.
        """
        self._page = page
        await self.show_page(interaction)

    # ── The Slot Select ───────────────────────────────────────────────────────

    async def act_on_slot(
        self,
        interaction: discord.Interaction,
        action:      SlotAction,
    ) -> None:
        """
        Do whatever the picked slot means.

        Three outcomes off one control, because the board's rule is
        that option *n* acts on slot *n* and what that does is the
        slot's own state: an empty slot opens the tag modal, a running
        one opens the cancel confirmation, and a finished one claims.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        action : `SlotAction`
            What was picked.
        """
        if action.is_add:
            await self._open_submit_modal(interaction)
            return

        if action.is_claim:
            await self._claim(interaction, action.slot)
            return

        await self._open_cancel_modal(interaction, action.slot)

    # ── Submitting ────────────────────────────────────────────────────────────

    async def _open_submit_modal(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Ask for the tag of the copy to send.

        Sent as a modal rather than deferred into, because a modal is
        the one response that cannot follow a deferral.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        """
        modal = SubmitCopyModal(on_submit=self._quote)
        await interaction.response.send_modal(modal)

    async def _quote(
        self,
        interaction: discord.Interaction,
        tag:         str,
    ) -> None:
        """
        Price what was typed and open the confirm screen on it.

        Nothing is paid here. A refusal leaves the screen on the board
        and answers with the embed explaining it, which is why a
        failed `resolve` never reaches `GradingConfirmPage`.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submission to answer.
        tag : `str`
            The tag as typed, unparsed.
        """
        try:
            async with self._service() as service:
                pending = await service.resolve(self._player_id, tag)
        except GradingError as error:
            await self._refuse(interaction, error)
            return

        self._pending = pending
        self._screen  = GradingScreen.CONFIRM
        await self.show_page(interaction)

    async def confirm(self, interaction: discord.Interaction) -> None:
        """
        Pay for the quoted submission and send the card away.

        Re-runs every check the quote ran, inside the service, because
        the confirm screen can sit for the view's whole timeout while
        the copy is committed elsewhere or the currency spent. A
        refusal returns to the board rather than back to a quote that
        is no longer true.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        """
        pending = self._pending

        if pending is None:
            # Nothing to confirm, which only happens if a stale
            # component is pressed after Back.
            await self.go_home(interaction)
            return

        try:
            async with self._service() as service:
                await service.submit(self._player_id, pending.tag)
        except GradingError as error:
            self._screen  = GradingScreen.HOME
            self._pending = None
            await self._refuse(interaction, error)
            return

        self._screen  = GradingScreen.HOME
        self._pending = None
        self._stale   = True
        await self.show_page(interaction)

    # ── Cancelling ────────────────────────────────────────────────────────────

    async def _open_cancel_modal(
        self,
        interaction: discord.Interaction,
        slot:        GradingSlot,
    ) -> None:
        """
        Ask the player to type the word before withdrawing a card.

        The cost is named in the field, because by the time the embed
        under the board arrives the currency is already spent and
        nothing refunds it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        slot : `GradingSlot`
            The submission being withdrawn.
        """
        row   = slot.submission
        modal = CancelGradingModal(
            on_submit = self._cancel_for(row.id),
            card_name = slot.card.name,
            cost      = row.cost,
            currency  = row.currency.label,
        )
        await interaction.response.send_modal(modal)

    def _cancel_for(
        self,
        submission_id: int,
    ) -> ItemCallback[bool]:
        """
        Bind a submission to the cancel modal's submit handler.

        The modal reports whether the word was typed and nothing about
        which submission it was typed for, so the ID is captured here
        rather than read back off a board the render may have replaced.

        Parameters
        ----------
        submission_id : `int`
            The submission being withdrawn.

        Returns
        -------
        The coroutine function the modal calls on submit.
        """
        async def submit(
            interaction: discord.Interaction,
            confirmed:   bool,
        ) -> None:
            await self._cancel(interaction, submission_id, confirmed)

        return submit

    async def _cancel(
        self,
        interaction:   discord.Interaction,
        submission_id: int,
        confirmed:     bool,
    ) -> None:
        """
        Withdraw a submission, if the word was typed.

        A near miss in the field is a no-op that redraws the board,
        not a refusal: the player declined, which is not an error.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submission to answer.
        submission_id : `int`
            The submission to withdraw.
        confirmed : `bool`
            Whether the confirmation word matched.
        """
        if not confirmed:
            await self.show_page(interaction)
            return

        try:
            async with self._service() as service:
                await service.cancel(self._player_id, submission_id)
        except GradingError as error:
            await self._refuse(interaction, error)
            return

        self._stale = True
        await self.show_page(interaction)

    # ── Claiming ──────────────────────────────────────────────────────────────

    async def _claim(
        self,
        interaction: discord.Interaction,
        slot:        GradingSlot,
    ) -> None:
        """
        Collect a finished submission and report the grade.

        The board is redrawn in place and the grade arrives as a
        follow-up under it, which is the notes' "short lived message
        below the core page": the player reads what they got without
        losing the screen they were on.

        No modal. A claim gives the player their card back with
        something on it, so there is nothing to confirm.

        The one action that invalidates the history
        -------------------------------------------
        A claim is what turns a `SUBMITTED` row into a `CLAIMED` one,
        so it is the only thing a player can do in a session that
        makes a list already read wrong. Clearing `_claims` here
        rather than rereading on every visit puts the invalidation in
        the one method that can cause it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        slot : `GradingSlot`
            The submission being claimed.
        """
        try:
            async with self._service() as service:
                result = await service.claim(
                    self._player_id, slot.submission.id,
                )
        except GradingError as error:
            await self._refuse(interaction, error)
            return

        self._stale  = True
        self._claims = None
        await self.show_page(interaction)

        await respond(
            interaction,
            embed        = GradingClaimEmbed(self._icons, result),
            delete_after = self.CLAIMED_DELETE_AFTER,
        )

    # ── Refusals ──────────────────────────────────────────────────────────────

    async def _refuse(
        self,
        interaction: discord.Interaction,
        error:       GradingError,
    ) -> None:
        """
        Answer a refused action with the embed that explains it, and
        redraw.

        The board is re-read as well as redrawn, because most of these
        refusals mean the view's copy of it was wrong: a full board, a
        copy already committed, a submission somebody else resolved.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        error : `GradingError`
            The refusal.
        """
        user  = interaction.user
        embed = resolve_error_embed(error, self._icons, user)

        self._stale = True
        await self.show_page(interaction)

        if embed is not None:
            await respond(interaction, embed=embed)
