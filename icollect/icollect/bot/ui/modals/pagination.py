from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    SelectOption,
    TextStyle,
    Interaction,
    ui,
)

from ..selects import MAX_SELECT_OPTIONS
from .generics import CallbackModal
from .helpers import whole_number

if TYPE_CHECKING:
    from typing import Callable
    from ..types import ItemCallback


__all__ = (
    "JumpPageModal",
)


class JumpPageModal(CallbackModal[int], title="Jump to Page"):
    """
    Jumps straight to a page, by picking one or by typing its number.

    A select wherever the whole listing fits in one: a list cannot be
    out of range, and each option is labelled with the rows it covers,
    so the choice is made on content rather than on arithmetic.

    Past twenty-five pages it has to be a text input
    ------------------------------------------------
    Discord caps a select at twenty-five options, so a longer listing
    could only ever offer its first twenty-five pages — which on a
    seventy-page binder means the jump control cannot reach page
    twenty-six at all, and the arrows are the only way past it. That is
    exactly the listing a player most needs to jump through.

    So the control is chosen from the length: the select while it can
    hold every page, a typed number beyond that. Both are declared
    below and the one that does not apply is removed on construction,
    which is what keeps each a plain field rather than a widget built
    at runtime.

    What a typed number costs is the property the select had for free:
    it can be out of range. It is clamped rather than refused, because
    a modal cannot reject a value and reopen itself — someone typing
    `999` on a seventy-page listing means the end, and sending them
    there is better than an error they have to reopen the modal to fix.
    Anything that is not a number at all leaves the page where it is.
    """

    page_select = ui.Label(
        text      = "Select a page",
        component = ui.Select(
            custom_id   = "page_select",
            placeholder = "Choose a page...",
            options     = [],
        ),
    )

    page_input = ui.Label(
        text        = "Page number",
        description = "",
        component   = ui.TextInput(
            custom_id  = "page_input",
            style      = TextStyle.short,
            required   = False,
            max_length = 6,
        ),
    )

    def __init__(
        self,
        current_page: int,
        total_pages:  int,
        page_range:   Callable[[int], str],
        on_submit:    ItemCallback[int],
    ) -> None:
        super().__init__(on_submit)

        self._total_pages = total_pages
        self._typed       = total_pages > MAX_SELECT_OPTIONS

        if self._typed:
            self._setup_input(current_page, total_pages)
            self.remove_item(self.page_select)
            return

        self._setup_select(current_page, total_pages, page_range)
        self.remove_item(self.page_input)

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_select(
        self,
        current_page: int,
        total_pages:  int,
        page_range:   Callable[[int], str],
    ) -> None:
        """Offer every page, each labelled with the rows it covers."""
        self.page_select.component.options = [
            SelectOption(
                label       = f"Page {number}",
                value       = str(number - 1),
                description = page_range(number - 1),
                default     = (number - 1) == current_page,
            )
            for number in range(1, total_pages + 1)
        ]

    def _setup_input(self, current_page: int, total_pages: int) -> None:
        """Ask for a number, stating the range and where the reader is."""
        component = self.page_input.component

        component.default     = str(current_page + 1)
        component.placeholder = str(total_pages)

        self.page_input.description = f"1 to {total_pages}."

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        page = self._read()

        if page is None:
            # Nothing chosen, or nothing a number could be read out of.
            # Acknowledge and leave the page where it is, rather than
            # failing the interaction.
            await interaction.response.defer()
            return

        await self._on_submit(interaction, page)

    def _read(self) -> int | None:
        """
        Read the page that was asked for, zero-based.

        Returns
        -------
        `int` | `None`
            The page, clamped into range, or None when the field was
            left empty or held something that is not a number.
        """
        if not self._typed:
            values = self.page_select.component.values
            return int(values[0]) if values else None

        typed = whole_number(self.page_input.component.value)

        if typed is None or typed < 1:
            return None

        return min(typed, self._total_pages) - 1
