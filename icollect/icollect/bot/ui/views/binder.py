from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import discord

from bot.embeds import (
    UnexpectedErrorEmbed,
    DiscardedDrawEmbed,
    resolve_error_embed,
)
from bot.utils import respond

from api.draw import DrawError

from .base import PagedView

from ..pages.binder import (
    BinderTablePage,
    BinderMenuPage,
    BinderOptions,
    CopyPage,
)
from ..types import BinderScope

if TYPE_CHECKING:
    from typing import (
        Protocol,
        Sequence,
    )
    from discord import ui
    from ..pages.base import Page
    from ..types import (
        ServiceFactory,
        ButtonCallback,
    )
    from bot.icons import IconRegistry
    from lib.types import PlayerID
    from api.collection import (
        CollectionService,
        CollectionHoldings,
        CopyHolding,
    )
    from api.draw import DrawService

    class GradingCog(Protocol):
        """
        What the binder needs of grading to put a control on a copy.

        Structural, so grading satisfies it by having the method and
        never imports the binder to say so. Resolved at runtime by
        name through `bot.get_cog`, which is why this type exists
        only for a checker.

        The second parameter is the difference from
        `CatalogView.WishlistCog`
        -------------------------------------------------------------
        A wish is a row in another table, so the card page it was
        pressed from is still correct afterwards. A submission writes
        `copies.state` on the row the copy page is rendering, so a
        page that does not redraw claims a card at the grader is
        available. `on_submitted` is this view's own `refresh`,
        handed over so the guest can say it changed something without
        knowing how the host draws it.
        """

        def copy_items(
            self,
            holding:      CopyHolding,
            on_submitted: ButtonCallback,
        ) -> list[ui.Item]: ...

    type GradingHandle = GradingCog | None

    # The factory the discard is taken through, or None where no
    # discard is offered. `DrawService` owns it because the payout
    # table is the draw section's; the binder is one more caller.
    type DiscardHandle = ServiceFactory[DrawService] | None


__all__ = (
    "BinderView",
)


LOG = logging.getLogger(__name__)


class BinderView(PagedView):
    """
    One player's collection: its front page, the table of their
    copies, and one copy.

    Three screens where there were four, and the state behind them is
    four fields. `_scope` says how much of the collection the table is
    showing *and whether the table is showing at all*, `_options` how
    it is filtered and sorted, `_page` which page of whichever list is
    on screen, and `_copy` which copy is open, if one is.

    No scope is the front page
    --------------------------
    `_scope` is `None` until the player picks one, and that is what
    `_current_page` reads as "show the menu". Picking the whole
    collection there sets `BinderScope()`, which is a scope that
    narrows nothing — so "nothing chosen yet" and "chosen: everything"
    are different states and the menu is not a fourth flag to keep in
    step with the other three.

    Going back is therefore one assignment in each direction, and
    cannot disagree with what is on screen: the copy page returns to
    the table by clearing `_copy`, and the table returns to the menu by
    clearing `_scope`.

    Rows are derived once per render
    --------------------------------
    `_rows` applies the scope and then the options to the loaded
    holdings, and both of the copy screens are handed the result. The
    table slices it into pages and the copy page steps through it, so
    "the next copy" means the same thing on both, filters included. It
    is a pass over copies already in memory, costing no query. The menu
    reads the series tallies instead, which the holdings carry
    already.

    Holdings, and when they are reloaded
    ------------------------------------
    Every screen reads one `CollectionHoldings`, built from a single
    read. Nothing here reloads it implicitly: scoping, paging and
    opening a copy are all operations over the list already in memory,
    so the whole session costs one read.

    The old four-level view reloaded on every move between levels,
    which is where its freshness came from. With the levels gone that
    mechanism has nothing left to trigger it, so the Refresh button
    replaces it: a draw landing while the binder is open appears when
    the player asks for it, and never costs a query they did not ask
    for. `_stale` is what carries the request as far as `_load`, which
    runs inside `show_page` after the interaction has been answered.

    The view holds a *factory* rather than a service, as the catalog's
    finder does: a session is opened for the one query and closed
    again, instead of being held open for the view's whole 180-second
    lifetime.

    The grading handle
    ------------------
    `grading` is the grading cog, or None when that extension is not
    loaded. The binder never imports it: `BinderCommands._show`
    resolves it by name through `bot.get_cog` and passes whatever it
    gets, so grading failing to load leaves the binder working with
    one fewer button rather than failing to load itself. Defaulting to
    None is also what keeps every existing construction site
    unchanged.

    The discard handle
    ------------------
    `discards` opens a `DrawService`, which is where the payout table
    and the soft delete live, or None where the copy page should offer
    no Discard at all. Passed only for the invoker's own binder, the
    same rule the grading handle follows and for the stronger version
    of the same reason: a discard destroys the row rather than moving
    it.

    `_confirming` is the whole of the confirm step. The copy page
    renders Cancel and Confirm instead of its usual controls while it
    is set, so the question and the answer are states of one screen
    rather than a second message.

    One player, start to finish
    ---------------------------
    The view carries the player ID it was opened for, and every screen
    and every reload reads that one collection. Whose it is was
    settled by the cog: `/binder` opens the invoker's, `View Cards`
    opens the player it was used on, and nothing in here can move
    between them.

    The handle is what keeps somebody else's binder read-only. Grading
    writes `copies.state` on the row the copy page renders, so the cog
    passes the handle only when the binder is the invoker's own and
    this view is handed None otherwise — the same thing a deployment
    without the grading extension gets.
    """

    def __init__(
        self,
        player_id: PlayerID,
        icons:     IconRegistry,
        service:   ServiceFactory[CollectionService],
        holdings:  CollectionHoldings,
        *,
        grading:   GradingHandle = None,
        discards:  DiscardHandle = None,
        timeout:   float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self._player_id = player_id
        self._icons     = icons
        self._service   = service
        self._holdings  = holdings
        self._grading   = grading
        self._discards  = discards

        # ── State ─────────────────────────────────────────────────────────────

        self._scope:   BinderScope | None = None
        self._options: BinderOptions      = BinderOptions.default()
        self._copy:    str | None         = None
        self._page:    int                = 0
        self._stale:   bool               = False

        self._confirming: bool = False

    # ── Rows ──────────────────────────────────────────────────────────────────

    def _rows(self) -> list[CopyHolding]:
        """
        Return the copies in scope, filtered and ordered.

        Scope first, because it is the cheapest test and every filter
        after it then runs over fewer rows. `CatalogOptions.apply`
        fixes the rest of the order — filters narrow, then the sort
        runs — so no page here can get it the other way round.

        Returns
        -------
        `list[CopyHolding]`
            Every copy the player asked to see, across every page.
            Empty while no scope is set, since the menu is on screen
            and nothing reads these.
        """
        scope  = self._scope
        copies = self._holdings.copies

        if scope is None:
            return []

        if not scope.is_all:
            copies = [row for row in copies if scope.admits(row.print)]

        return self._options.apply(copies)

    @property
    def holdings(self) -> CollectionHoldings:
        """The collection every screen currently renders from."""
        return self._holdings

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Resolve the page for the current state, deepest first: a copy,
        the table, or the front page.

        No scope means the front page, which is where every session
        starts. Order is the whole logic, and each step down is one
        field being set.

        A copy is identified by its tag rather than held as an object,
        because the object is replaced on every reload. A tag the
        current rows no longer carry — a copy traded away, or filtered
        out by options set since — falls back to the table rather than
        rendering a copy the player does not hold.

        Returns
        -------
        `Page`
            The page to render.
        """
        scope = self._scope

        if scope is None:
            return BinderMenuPage(
                view     = self,
                icons    = self._icons,
                holdings = self._holdings,
                page     = self._page,
            )

        rows = self._rows()

        if self._copy is not None:
            index = self._index_of(rows, self._copy)

            if index is None:
                LOG.debug(
                    "Player %s no longer holds copy %s; falling back.",
                    self._player_id,
                    self._copy,
                )
                self._copy = None
            else:
                return CopyPage(
                    self, self._icons, rows, index, self._grading,
                    discard    = self._discards is not None,
                    confirming = self._confirming,
                )

        return BinderTablePage(
            view     = self,
            icons    = self._icons,
            holdings = self._holdings,
            scope    = scope,
            options  = self._options,
            rows     = rows,
            page     = self._page,
        )

    @staticmethod
    def _index_of(
        rows: Sequence[CopyHolding],
        tag:  str,
    ) -> int | None:
        """
        Find where a copy sits in the rows, by its tag.

        Parameters
        ----------
        rows : `Sequence[CopyHolding]`
            The rows to search.
        tag : `str`
            The tag to find. Unique per player, so at most one row
            carries it.

        Returns
        -------
        `int` | `None`
            The position, or None when no row carries that tag.
        """
        return next(
            (
                index
                for index, row in enumerate(rows)
                if row.copy.tag == tag
            ),
            None,
        )

    def _log(
        self,
        interaction: discord.Interaction,
        what:        str,
        **detail,
    ) -> None:
        """Record a navigation step, with whatever identifies it."""
        user  = interaction.user
        pairs = ", ".join(f"{key}={value}" for key, value in detail.items())
        LOG.debug(
            "User %s (%s) %s%s",
            user.name,
            user.id,
            what,
            f" ({pairs})" if pairs else "",
        )

    # ── Entry ─────────────────────────────────────────────────────────────────

    async def open(self, interaction: discord.Interaction) -> None:
        """
        Open the binder on its front page.

        Takes no depth, because there is none to take. The command's
        three parameters resolved to one of four pages; there is one
        way in now, and the scope is picked on screen.

        Does not reload: the cog has just read the holdings in order to
        decide whether there was anything to open.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._log(interaction, "opened their binder")
        await self.show_page(interaction)

    # ── Front Page ────────────────────────────────────────────────────────────

    async def go_menu(self, interaction: discord.Interaction) -> None:
        """
        Return to the front page, closing whatever was being browsed.

        Clearing the scope is the whole of it, because that is what
        `_current_page` reads. The page number goes with it: the menu's
        pages index series and the table's index copies, and the two
        share one field.

        The filters are cleared too. They describe a table that is no
        longer on screen, and a player who comes back out to the front
        page and opens another series does not expect a name search
        from the last one still narrowing it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._scope   = None
        self._options = BinderOptions.default()
        self._copy    = None
        self._page    = 0
        await self.show_page(interaction)

    # ── Holdings ──────────────────────────────────────────────────────────────

    async def _load(self) -> None:
        """
        Re-read the player's collection, if Refresh asked.

        Every other render — a page turn, a scope change, opening a
        copy — is a pass over the list already held, so the flag is the
        whole of the decision. Opens a session for the one query and
        closes it again.
        """
        if not self._stale:
            return

        self._stale = False

        async with self._service() as service:
            self._holdings = await service.load(self._player_id)

    async def refresh(self, interaction: discord.Interaction) -> None:
        """
        Re-read the collection, keeping the scope and the page.

        What a level transition used to do as a side effect. The copy
        on screen is kept too, by tag, so a refresh from the copy page
        lands back on the same copy unless it is gone.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._log(interaction, "refreshed their binder")
        self._stale = True
        await self.show_page(interaction)

    # ── Table ─────────────────────────────────────────────────────────────────

    async def go_table(self, interaction: discord.Interaction) -> None:
        """
        Return to the table, closing the copy that was open.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._copy = None
        await self.show_page(interaction)

    async def set_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """
        Turn to another page, of whichever list is on screen.

        One field for both, because only one of the two listings is
        ever showing and every transition between them resets it.
        """
        self._page = page
        await self.show_page(interaction)

    async def go_scope(
        self,
        interaction: discord.Interaction,
        scope:       BinderScope,
    ) -> None:
        """
        Open the table on a scope, or narrow the one it is showing.

        Both screens' selects arrive here: the front page picks the
        whole collection or a series, and the table narrows to an
        expansion or back up to its series.

        Returns to the first page, because the page a player was on
        indexes a different list once the scope changes — and, coming
        from the front page, indexed series rather than copies.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        scope : `BinderScope`
            What to show. A scope with nothing set is the whole
            collection, which is what the front page's first option
            sends.
        """
        self._log(interaction, "scoped their binder", scope=scope.label)

        self._scope = scope
        self._copy  = None
        self._page  = 0
        await self.show_page(interaction)

    async def update_options(
        self,
        interaction: discord.Interaction,
        options:     BinderOptions | None = None,
    ) -> None:
        """
        Apply new filters and a new order, returning to the first page.

        None is the defaults, which is what the Reset button sends.

        The scope survives, because scope and options answer different
        questions: a player who narrowed to Base Set and then searched
        for a name meant to search within it. The open copy does not,
        for the opposite reason: the filter that just ran may have
        excluded it, and a copy page over a row the table no longer
        shows has no previous and no next.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        options : `BinderOptions` | `None`
            The options to apply. None restores the defaults.
        """
        self._options = options or BinderOptions.default()
        self._copy    = None
        self._page    = 0
        await self.show_page(interaction)

    # ── One Copy ──────────────────────────────────────────────────────────────

    async def go_copy(
        self,
        interaction: discord.Interaction,
        holding:     CopyHolding,
    ) -> None:
        """
        Open one copy, picked from the table.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        holding : `CopyHolding`
            The copy that was picked. Only its tag is kept, which is
            what survives a reload.
        """
        tag = holding.copy.tag
        self._log(interaction, "opened a binder copy", tag=tag)

        self._copy = tag
        await self.show_page(interaction)

    async def go_copy_at(
        self,
        interaction: discord.Interaction,
        index:       int,
    ) -> None:
        """
        Open the copy at one position in the current rows.

        How previous and next step: the buttons know where they are and
        hand back where to go, the same contract the pagination
        controls use. An index outside the rows is ignored rather than
        raising, which can only happen if the list shrank between the
        render and the press.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        index : `int`
            The position to open.
        """
        rows = self._rows()

        if 0 <= index < len(rows):
            self._copy = rows[index].copy.tag

        await self.show_page(interaction)

    # ── Discarding ────────────────────────────────────────────────────────────

    def _open_holding(self) -> CopyHolding | None:
        """
        The copy the page is rendering, or None if it is gone.

        Resolved the way `_current_page` resolves it, by tag against
        the current rows, because a discard is confirmed some presses
        after it was asked for and the copy can have left the list in
        between.

        Returns
        -------
        `CopyHolding` | `None`
            The open copy, or None when no copy is open or the tag no
            longer resolves.
        """
        tag = self._copy

        if tag is None:
            return None

        rows  = self._rows()
        index = self._index_of(rows, tag)

        return None if index is None else rows[index]

    async def ask_discard(self, interaction: discord.Interaction) -> None:
        """
        Ask before anything is thrown away.

        The press that swaps the copy page's controls for Cancel and
        Confirm. Nothing is read and nothing is written: this is a
        state change and a redraw, so a player who meant to press
        something else has cost themselves one click.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._confirming = True
        await self.show_page(interaction)

    async def cancel_discard(self, interaction: discord.Interaction) -> None:
        """
        Keep the copy, and put the page's own controls back.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._confirming = False
        await self.show_page(interaction)

    async def confirm_discard(self, interaction: discord.Interaction) -> None:
        """
        Throw the open copy away, and say what it paid.

        The redraw comes before the receipt, for the reason
        `GradingCommands._submit` states: `show_page` defers and then
        edits the original response, so a receipt sent first would
        consume the response and leave the edit pointing at it.

        Nothing is put back on screen by this handler. The copy is
        gone from the reloaded holdings, so `_current_page` finds the
        tag unresolvable and falls back to the table — which is the
        correct screen for a copy that no longer exists, and already
        how the binder answers a copy traded away mid-session.

        A refusal leaves the collection alone and reports itself the
        same way, since a copy the service would not destroy is still
        there to render.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        """
        self._confirming = False
        holding          = self._open_holding()

        if self._discards is None or holding is None:
            # A stale press: the handle was never passed, or the copy
            # left the rows while the question was on screen.
            await self.show_page(interaction)
            return

        card = holding.card
        copy = holding.copy

        try:
            async with self._discards() as service:
                outcome = await service.discard(self._player_id, copy.id)
        except DrawError as error:
            await self.show_page(interaction)
            await self._refuse(interaction, error)
            return

        self._log(interaction, "discarded a binder copy", tag=copy.tag)

        self._stale = True
        await self.show_page(interaction)
        await respond(
            interaction,
            embed = DiscardedDrawEmbed(self._icons, card, outcome),
        )

    async def _refuse(
        self,
        interaction: discord.Interaction,
        error:       Exception,
    ) -> None:
        """
        Answer a refused discard with the embed that explains it.

        `resolve_error_embed` words no sentence for
        `CopyNotDiscardable`, deliberately — it means the copy is
        already gone or was never theirs, and there is nothing the
        player can do about either. That comes back as None and is
        answered generically, which is what `DrawCommands._discard_draw`
        does with the same failure.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer. Already responded to by the
            redraw, so this is a followup.
        error : `Exception`
            The refusal to word.
        """
        icons = self._icons
        embed = resolve_error_embed(error, icons, interaction.user)

        if embed is None:
            LOG.warning(
                "Player %s could not discard copy %s: %r",
                self._player_id,
                self._copy,
                error,
            )
            embed = UnexpectedErrorEmbed(icons)

        await respond(interaction, embed=embed)
