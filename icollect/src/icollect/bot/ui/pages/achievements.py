from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from bot.embeds import AchievementsEmbed

from .base import ListPage
from ..selects import AchievementGroupSelect

if TYPE_CHECKING:
    import discord
    from discord import (
        Member,
        User,
    )
    from lib.enums import AchievementGroup
    from bot.icons import IconRegistry
    from api.achievements import (
        AchievementEntry,
        AchievementBoard,
    )
    from ..views.achievements import AchievementsView


__all__ = (
    "AchievementsPage",
)


class AchievementsPage(ListPage["AchievementsView"]):
    """
    One page of a player's achievements.

    Rows are the entries the service already read, so `get_rows`
    returns them as they stand: the read ran once when the page was
    opened and a page turn slices what is in memory. `ListPage` does
    the slicing and builds the controls.

    A page turn finds nothing newer, because nothing earns an
    achievement while a player reads about them: evaluation runs on
    the action that advanced one, and opening this page is not an
    action. `TransactionsPage` pages in memory for the same reason.

    Eight rows to a page rather than the inherited twenty-five. An
    entry is two lines, a name and its hint, and twenty-five of those
    is past reading as well as past the embed's description limit.

    One group at a time
    -------------------
    The rows are the group the view is on, narrowed here rather than
    in the service: the board already holds every entry the player may
    see, so switching group is a slice of what is in memory, the way a
    page turn is. The narrowed board is what the embed renders, so the
    standing above the rows is that group's and not the file's.

    Components
    ----------
    The group select, when the board has more than one group, and the
    pagination controls. Nothing else: there is nothing on an
    achievement to open, and nowhere to go back to, since the command
    has no previous screen and the profile button opens this beside
    the profile rather than over it.
    """

    ROWS_PER_PAGE: ClassVar[int] = 8
    SELECT_ROW:    ClassVar[int] = 0

    def __init__(
        self,
        view:  AchievementsView,
        icons: IconRegistry,
        board: AchievementBoard,
        user:  User | Member,
        group: AchievementGroup | None = None,
        page:  int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._board  = board
        self._user   = user
        self._group  = group
        self._scoped = board.for_group(group)

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[AchievementEntry]:
        """
        Return every entry the group on screen holds.

        Returns
        -------
        `list[AchievementEntry]`
            Every entry in the group, across all pages, in file order.
        """
        return list(self._scoped.entries)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return AchievementsEmbed(
            self._icons,
            self._scoped,
            self._user,
            self.get_page_rows(),
            self._group,
        )

    def build_items(self) -> list[discord.ui.Item]:
        return [
            *self._build_navigation(),
            *self.build_pagination_items(self._view.set_page),
        ]

    def _build_navigation(self) -> list[discord.ui.Item]:
        """
        The group select, unless there is nowhere to navigate.

        Read off the whole board rather than the narrowed one, which
        is the only place the other groups are still visible.

        Returns
        -------
        `list[discord.ui.Item]`
            The select, or nothing. One group is not a select holding
            the group you are already on; it is no select.
        """
        groups = self._board.groups

        if len(groups) < 2:
            return []

        return [
            AchievementGroupSelect(
                icons    = self._icons,
                rows     = groups,
                current  = self._group,
                on_click = self._view.set_group,
                row      = self.SELECT_ROW,
            ),
        ]
