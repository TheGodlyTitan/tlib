from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
    cast,
)
import contextlib
import logging

from discord import (
    HTTPException,
    NotFound,
    ui,
)

from bot.handler import resolve_response_embed
from bot.utils import respond

if TYPE_CHECKING:
    import discord
    from discord import (
        InteractionMessage,
        Message,
    )
    from bot.client import BotClient
    from ..pages.base import Page


__all__ = (
    "BaseView",
    "PagedView",
)


LOG = logging.getLogger(__name__)


class BaseView(ui.View):
    """
    Base for every view in the project, paging or not.

    Holds the two things discord.py leaves to the application and no
    view here supplied: an answer to a component that raises, and a
    message that stops accepting input once the view expires.

    What `ui.View` does without this
    --------------------------------
    `View.on_error` logs the exception to the library's own logger and
    returns. The interaction is never answered, so Discord shows "This
    interaction failed" and the player is told nothing. Every command
    in the bot has had `bot/handler.py` resolving an error into the
    embed that explains it since the handler was centralised; the
    component half never called it.

    `View.on_timeout` does nothing at all, which leaves a dead
    component tree looking live on a message nobody can clear.

    The message, and why it is a class attribute
    --------------------------------------------
    `on_timeout` carries no interaction, so disabling the controls
    only reaches the screen if the view kept the message it rendered
    onto. `PagedView.show_page` assigns it from the edit it performs,
    and `DrawView` is handed one by the cog that sent its result.
    Declared here rather than set in an `__init__`, so neither of them
    and none of the views that never render through this class has to
    pass anything up.
    """
            
    _message: InteractionMessage | Message | None = None

    # ── Responding ────────────────────────────────────────────────────────────

    @staticmethod
    async def _defer(interaction: discord.Interaction) -> None:
        """
        Acknowledge an interaction before doing slow work.

        A component press has three seconds to be answered, and a
        query, an aggregate or a content resync can take longer. A
        bare `defer` on a component is `DEFERRED_UPDATE_MESSAGE`,
        which renders no loading state, so the player sees nothing
        between the press and the edit that follows.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to acknowledge.
        """
        if not interaction.response.is_done():
            await interaction.response.defer()

    # ── Failures ──────────────────────────────────────────────────────────────

    async def on_error(
        self,
        interaction: discord.Interaction,
        error:       Exception,
        item:        ui.Item,
    ) -> None:
        """
        Answer a failed component with the embed that explains it.

        Routed through the same resolver the commands use, so a refusal
        a cog words is worded identically whether it arrived by command
        or by button. A refusal that already answered the interaction
        comes back as None and is left alone.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the component failed on.
        error : `Exception`
            What the callback raised.
        item : `ui.Item`
            The component that raised. Unused: the resolver words the
            error, not the control.
        """
        client = cast("BotClient", interaction.client)
        embed  = resolve_response_embed(interaction, error, client.icons)

        if embed is not None:
            await respond(interaction, embed=embed)

    # ── Expiry ────────────────────────────────────────────────────────────────

    async def on_timeout(self) -> None:
        """
        Disable every component and put the dead tree on screen.

        Disabled rather than deleted: someone who left a view open on
        a set of figures should still be able to read them, and a dead
        Delete button is safer than a live one on a stale record.

        A view that never rendered through `show_page` has no message
        and so nothing to edit. The edit itself can fail for reasons
        none of which is worth reporting: the player dismissed the
        ephemeral, something else edited past it, or the interaction
        token expired.
        """
        for item in self.children:
            item.disabled = True

        if self._message is None:
            return

        with contextlib.suppress(HTTPException):
            await self._message.edit(view=self)


class PagedView(BaseView):
    """
    Base for a view that renders one `Page` at a time.

    A paging view holds the state, resolves a page from it, and puts
    that page on screen. Only the first of those differs between
    features: the binder holds a scope, its filters and one copy, the
    catalog holds a series, an expansion, a card and a search, the
    admin panel holds a section and a scope, and a transaction list
    holds a page number.

    Subclasses implement `_current_page`, and `_load` when a page they
    resolve reads the database. Nothing else.

    One order, and it cannot be got wrong
    -------------------------------------
    `show_page` answers the interaction, then loads, then renders, then
    edits. The answer comes first because Discord allows three seconds
    for one and a query, an aggregate or a resync can take longer. Two
    views used to load before answering, across seven methods, which
    worked only because the queries were fast; the order said
    otherwise.

    Which message a view lives on
    -----------------------------
    `show_page` only ever edits, so whoever opens the view decides,
    through how they defer. A bare `defer` from a component edits the
    message the component sat on, and `defer(ephemeral=True)` opens a
    new ephemeral message to edit instead, which is how the profile's
    buttons open a binder beside the profile rather than over it. The
    three send paths this replaced each answered that differently.
    """

    # ── Loading ───────────────────────────────────────────────────────────────

    async def _load(self) -> None:
        """
        Fetch whatever the current state needs before it renders.

        Runs on every render, after the interaction has been answered,
        which is the whole reason it lives here rather than in the
        navigation methods. A page turn renders too, so a subclass
        whose load is a query guards it against its own state rather
        than querying every time.
        """

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Resolve the page for the current state.

        Returns
        -------
        `Page`
            The page to render.
        """
        raise NotImplementedError

    async def show_page(self, interaction: discord.Interaction) -> None:
        """
        Answer the interaction with the current state, in place.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        await self._defer(interaction)
        await self._load()

        page = self._current_page()

        self.clear_items()
        for item in page.build_items():
            self.add_item(item)

        try:
            self._message = await interaction.edit_original_response(
                embed = page.build_embed(),
                view  = self,
            )
        except NotFound:
            # The player dismissed the ephemeral, or the token expired.
            # Nothing to draw on and nothing to report.
            LOG.debug("Interaction gone before a page could be shown.")
