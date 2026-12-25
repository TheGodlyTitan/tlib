from __future__ import annotations
from typing import TYPE_CHECKING

from .base import PagedView
from ..pages.achievements import AchievementsPage

if TYPE_CHECKING:
    import discord
    from lib.enums import AchievementGroup
    from bot.icons import IconRegistry
    from api.achievements import AchievementBoard


__all__ = (
    "AchievementsView",
)


class AchievementsView(PagedView):
    """
    A player reading their own achievements, one group at a time.

    One page type and two pieces of state, the group on screen and the
    page number within it. `AchievementsPage` builds the embed and the
    controls; this holds the board they are built from.

    Which group it opens on
    -----------------------
    The first group the board has an entry in, which is the first one
    the file defines, so the page opens where the file starts rather
    than on a group chosen here. An empty board has no group, and
    there is nothing to show or navigate either way.

    Read once, paged in memory
    --------------------------
    The board is handed in by the cog, which read it before the view
    existed, and no page turn goes back to the database. Nothing earns
    an achievement while a player reads about them: evaluation runs on
    the action that advanced one, and reading is not an action. The
    binder pays for a reload between levels because a count can move;
    this cannot.

    It also means the view holds no session and no service, so nothing
    is kept open for the three minutes a player might read for.

    One player, start to finish
    ---------------------------
    The page shows the hints for achievements not yet earned, so it is
    private to the player who asked for it. The view carries the user
    it was opened for and takes no target, so there is no path through
    it that reads somebody else's board.

    Components
    ----------
    The group select and the pagination controls, both from
    `AchievementsPage`.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        board:   AchievementBoard,
        user:    discord.User | discord.Member,
        *,
        timeout: float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)

        self._icons = icons
        self._board = board
        self._user  = user
        self._group = next(iter(board.groups), None)
        self._page  = 0

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> AchievementsPage:
        """
        Resolve the page for the group and page number on screen.

        One page type, so the group and the page number are the whole
        state. The page narrows the board to the group itself, which
        is why the whole board is handed over.

        Returns
        -------
        `AchievementsPage`
            The page to render.
        """
        return AchievementsPage(
            self,
            self._icons,
            self._board,
            self._user,
            self._group,
            self._page,
        )

    # ── Navigation ────────────────────────────────────────────────────────────

    async def set_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """
        Turn to a page and redraw.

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

    async def set_group(
        self,
        interaction: discord.Interaction,
        group:       AchievementGroup,
    ) -> None:
        """
        Switch to another group and redraw from its first page.

        The page number goes back to zero, because page 1 of one group
        is not page 1 of another: keeping it would open a player on
        page 3 of a group that has one page, or on rows they never
        asked to skip.

        Nothing is re-read. The board holds every group already, so a
        group change is a redraw over what is in memory.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        group : `AchievementGroup`
            The group to show, which may be the one already shown.
        """
        self._group = group
        self._page  = 0
        await self.show_page(interaction)
