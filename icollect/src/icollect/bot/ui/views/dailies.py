from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
import logging

from bot.embeds import (
    DailyClaimEmbed,
    resolve_error_embed,
)
from bot.utils import respond

from api.dailies import DailyError

from .base import PagedView

from ..pages.dailies import DailyHomePage

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from lib.types import PlayerID
    from api.dailies import (
        DailyService,
        DailyBoard,
    )
    from ..pages.base import Page
    from ..types import ServiceFactory


__all__ = (
    "DailyView",
)


LOG = logging.getLogger(__name__)


class DailyView(PagedView):
    """
    One player's dailies board, and the claim they make from it.

    One screen, so no screen enum and no navigation: `_current_page`
    returns `DailyHomePage` unconditionally. Starting from an enum is
    what `GradingView` does, and it is right there because four
    screens arrived over four versions; here there is one and none
    planned.

    Three fields of state: the board the last read returned, whether
    the next render should re-read it, and the player it belongs to.

    A claim redraws the board and reveals itself underneath
    ------------------------------------------------------
    `claim` already returns the board as it stands after writing, so
    the screen is correct in the same interaction without a second
    read. The reveal is a follow-up carrying `DailyClaimEmbed`, which
    is how a grading claim answers: the player reads what they got
    without losing the screen they were on.

    `_stale` is therefore never set by a claim. It exists for the
    refusal path, where the board on screen is the thing that was
    wrong.

    Every refusal is caught, never raised past a component
    ------------------------------------------------------
    A `ui.Button.callback` does not reach the cog's error handler, and
    `BaseView.on_error` would answer on an interaction the view has
    already deferred. So the claim wraps its service call and answers
    in place, leaving the screen where it was.

    The view holds a factory, not a service
    ---------------------------------------
    A session held for the view's whole 180 seconds is a connection
    kept open while a player reads. The claim opens its own and closes
    it again, which is the shape `GradingView` and `BinderView` both
    take.

    One player, start to finish
    ---------------------------
    A board is private to its owner, and a claim pays the player who
    pressed. The view carries the player ID it was opened for and
    never takes a target.
    """

    # The reveal deletes itself, so a run of claims does not push the
    # board off the top of the channel. Long enough to read, which is
    # all it has to be: the figures it carries are also on the profile
    # and in the balances it names. `AdminView` deletes its results
    # the same way.
    REVEAL_TTL: ClassVar[float] = 15.0

    def __init__(
        self,
        player_id: PlayerID,
        icons:     IconRegistry,
        service:   ServiceFactory[DailyService],
        board:     DailyBoard,
        *,
        timeout:   float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self._player_id = player_id
        self._icons     = icons
        self._service   = service
        self._board     = board

        # ── State ─────────────────────────────────────────────────────────────

        self._stale: bool = False

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Resolve the page for the current state.

        Returns
        -------
        `Page`
            `DailyHomePage`, always. One screen.
        """
        return DailyHomePage(self, self._icons, self._board)

    async def _load(self) -> None:
        """
        Re-read the board when the last action made it wrong.

        Guarded by `_stale`, so an ordinary render is a pass over the
        board already held. A successful claim sets nothing: it is
        handed the new board by the service that wrote it.
        """
        if not self._stale:
            return

        self._stale = False

        async with self._service() as service:
            self._board = await service.load(self._player_id)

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
        LOG.debug("Player %s opened their dailies board.", self._player_id)
        await self.show_page(interaction)

    # ── Claiming ──────────────────────────────────────────────────────────────

    async def claim(self, interaction: discord.Interaction) -> None:
        """
        Claim today's reward, redraw the board, and reveal what it paid.

        The board comes off the result rather than from a second read,
        so the streak and the calendar behind the reveal are already
        correct when it is read.

        The reveal is sent with `wait=True` and deleted after
        `REVEAL_TTL`, which is the only reason it is a bare followup
        rather than a `respond`: a message nobody holds cannot be
        deleted. The deletion runs in the background and swallows its
        own failures, so a reveal nobody deleted is never an error on
        the next claim.

        The press is acknowledged before the claim is made
        -------------------------------------------------
        Discord allows three seconds to answer a component press and
        then discards the token. A claim is the heaviest write the
        feature has — a status read, an insert, the month's rows, the
        grants and their commit — so it is exactly the one that runs
        past that. `show_page` defers, but it only runs once the claim
        has already returned, which leaves the whole transaction
        happening on an interaction Discord has not been told about:
        past three seconds the edit and the reveal both go to a dead
        token, and `show_page` swallows its own `NotFound`, so the row
        is written and nothing is sent. `AdminView` defers ahead of its
        service call for the same reason. `_defer` is a no-op once the
        response is done, so `show_page` still answers an opening
        interaction the command deferred.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        """
        await self._defer(interaction)

        try:
            async with self._service() as service:
                result = await service.claim(self._player_id)
        except DailyError as error:
            await self._refuse(interaction, error)
            return

        self._board = result.board
        await self.show_page(interaction)

        reveal = await interaction.followup.send(
            embed     = DailyClaimEmbed(self._icons, result),
            ephemeral = True,
            wait      = True,
        )
        await reveal.delete(delay=self.REVEAL_TTL)

    # ── Refusals ──────────────────────────────────────────────────────────────

    async def _refuse(
        self,
        interaction: discord.Interaction,
        error:       DailyError,
    ) -> None:
        """
        Re-read the board a refused claim proves was wrong, and redraw.

        The redraw is the answer. `AlreadyClaimedError` is the one
        refusal a player can reach, and it means the screen they
        pressed was drawn before they claimed: the fresh board disables
        the button and says when the next claim opens, which is more
        than a refusal embed would. `resolve_error_embed` words no
        dailies refusal and returns None for one, so nothing is sent
        under it.

        The call is still made, because a `DailyError` the resolver
        does learn to word later arrives here with nothing to change.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        error : `DailyError`
            The refusal.
        """
        user  = interaction.user
        embed = resolve_error_embed(error, self._icons, user)

        self._stale = True
        await self.show_page(interaction)

        if embed is not None:
            await respond(interaction, embed=embed)
