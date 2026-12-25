from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import CopyEmbed
from ...buttons import (
    PreviousPageButton,
    NextPageButton,
    CallbackButton,
    BackButton,
)

from ..base import Page

if TYPE_CHECKING:
    import discord
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.collection import CopyHolding
    from ...views.binder import (
        GradingHandle,
        BinderView,
    )


__all__ = (
    "CopyPage",
)


class CopyPage(Page):
    """
    One copy a player owns, in full.

    The second of the binder's two screens, and the first place in the
    bot a copy's tag, grade, provenance and print sequence have ever
    been readable.

    A `Page` rather than a `ListPage`: there is one record on screen, so
    there is nothing to slice and no page count to derive.

    Stepping through the list it was opened from
    -------------------------------------------
    Previous and next walk the same rows the table was showing, filters
    and scope included, rather than the whole collection. Flipping
    through seven copies of one card after a name search is one click
    each, where returning to the table and reopening the select is
    three. It takes the index rather than the copy for exactly that
    reason: the neighbours are positions in a list, not facts about the
    copy.

    The one screen in the binder that can be acted on
    -------------------------------------------------
    Every other binder page reads. This one carries a control that
    writes, contributed by the grading extension, so the facts on it
    can be made wrong by the player looking at them. The redraw is
    that control's own: grading calls the view's `refresh` once a
    submission lands, rather than the player being asked to press
    anything.

    Throwing the copy away
    ----------------------
    Discard is the binder's own control rather than a contributed one,
    and the only thing in here that destroys a row. It is offered on
    the owner's binder alone, for the reason the grading handle is:
    `discard` is None on somebody else's, and the page then reads
    exactly as it did before the button existed.

    Confirming takes the screen over
    --------------------------------
    A press leaves Cancel and Confirm and nothing else — not the
    navigation, and not what grading contributed. Everything else on
    this page either moves off it or writes to the copy being thrown
    away, so leaving any of it pressable offers a player mid-decision
    a way to act on a copy that is about to be gone.

    `DrawView` swaps the same pair onto the draw message, under the
    `CONFIRM_DISCARDS` setting. The setting is not read here: it is
    worded about a card the player just drew and answers a ten-second
    window, where this discard is reached by browsing and asks every
    time.

    Components
    ----------
    `BackButton`, to the table.
    `PreviousPageButton` and `NextPageButton`, stepping one copy.
    Discard, on the owner's binder.
    Whatever the grading extension contributes for this copy, if it is
    loaded. See `build_items`.

    While confirming, Cancel and Confirm, and none of the above.
    """

    BUTTON_ROW = 0

    def __init__(
        self,
        view:       BinderView,
        icons:      IconRegistry,
        rows:       Sequence[CopyHolding],
        index:      int,
        grading:    GradingHandle = None,
        *,
        discard:    bool = False,
        confirming: bool = False,
    ) -> None:
        self._view       = view
        self._icons      = icons
        self._rows       = rows
        self._index      = index
        self._grading    = grading
        self._discard    = discard
        self._confirming = confirming

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return CopyEmbed(
            icons   = self._icons,
            holding = self._rows[self._index],
        )

    def build_items(self) -> list[discord.ui.Item]:
        """
        The navigation, Discard, and whatever grading offers for this
        copy — or, while a discard is being confirmed, the two
        answers to it and nothing else.

        The binder asks and renders the answer. It does not know what
        the control is, when it applies, or what it does, so a copy
        nobody may grade and a grading extension that failed to load
        both come back as an empty list and read the same here.

        `refresh` is handed over as the callback grading calls when it
        has changed the copy on screen. The page carries no Refresh of
        its own: every figure on it is a fact about one copy, and the
        only thing that moves it is the control grading contributes.

        Returns
        -------
        `list[discord.ui.Item]`
            Cancel and Confirm while a discard is being confirmed.
            Otherwise the navigation, Discard where it is offered, and
            whatever grading adds. A select is placed on a row of its
            own by discord.py, so what grading offers never crowds the
            navigation.
        """
        if self._confirming:
            return self._confirm_items()

        icons   = self._icons
        view    = self._view
        step    = view.go_copy_at
        refresh = view.refresh
        holding = self._rows[self._index]

        items: list[discord.ui.Item] = [
            BackButton(
                icons    = icons,
                on_click = view.go_table,
            ),
            PreviousPageButton(
                icons    = icons,
                page     = self._index,
                on_click = step,
            ),
            NextPageButton(
                icons       = icons,
                page        = self._index,
                total_pages = len(self._rows),
                on_click    = step,
            ),
        ]

        if self._discard:
            items.append(
                CallbackButton(
                    on_click = view.ask_discard,
                    emoji    = icons.get_ui("trash"),
                    label    = "Discard",
                    style    = ButtonStyle.danger,
                    row      = self.BUTTON_ROW,
                ),
            )

        if self._grading is not None:
            items.extend(self._grading.copy_items(holding, refresh))

        return items

    def _confirm_items(self) -> list[discord.ui.Item]:
        """
        The pair a player answers the discard with.

        Cancel first, as `GradingConfirmPage` orders it: the way out
        sits where Back sat a moment ago, so the button under the
        cursor is the harmless one.

        Returns
        -------
        `list[discord.ui.Item]`
            Cancel and Confirm.
        """
        icons = self._icons
        view  = self._view

        return [
            CallbackButton(
                on_click = view.cancel_discard,
                emoji    = icons.get_ui("x_red"),
                label    = "Cancel",
                style    = ButtonStyle.secondary,
                row      = self.BUTTON_ROW,
            ),
            CallbackButton(
                on_click = view.confirm_discard,
                emoji    = icons.get_ui("check"),
                label    = "Confirm",
                style    = ButtonStyle.danger,
                row      = self.BUTTON_ROW,
            ),
        ]
