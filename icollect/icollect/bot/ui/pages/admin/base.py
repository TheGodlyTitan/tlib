from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle, ui

from ...buttons import (
    CallbackButton,
    ExitButton,
)
from ...selects import LabelledSelect
from ..base import Page

from ...types import AdminSection

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from ..views.admin import AdminView


__all__ = (
    "AdminPage",
)


class AdminPage(Page):
    """
    Shared chrome for every admin panel.

    The control panel is the only page carrying the section select. Every
    other page carries Back, which is what made the select removable: a
    panel that is one press from the hub and one select from anywhere does
    not need the select on all seven pages, and having it there meant the
    same jump was reachable two ways on every screen.

    Rows are fixed rather than packed, because Discord allows five and a
    panel that grew a component would otherwise silently reflow the
    controls an admin has learned the position of.

    The control row's order is fixed too
    ------------------------------------
    Back is always leftmost and Refresh always sits beside it, so the
    press that leaves a page is in the same place on every page. The hub
    has nowhere to go back to, so Close takes that position instead.
    Anything a page adds lands to the right of both, through
    `build_navigation`.

    Subclasses
    ----------
    Override `build_embed`, `build_controls` if the panel has components
    of its own, and `build_navigation` for a button that belongs on the
    control row. Rows 1 to 3 are theirs; 0 and 4 are not.
    """

    SECTION_ROW = 0
    CONTROL_ROW = 4

    def __init__(
        self,
        view:    AdminView,
        icons:   IconRegistry,
        section: AdminSection | None = None,
    ) -> None:
        self._view    = view
        self._icons   = icons
        self._section = section

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_controls(self) -> list[ui.Item]:
        """
        The panel's own components, on rows 1 to 3.

        Returns
        -------
        `list[ui.Item]`
            Empty by default. A read-only panel needs none.
        """
        return []

    def build_navigation(self) -> list[ui.Item]:
        """
        Extra control-row buttons, placed after Back and Refresh.

        Returns
        -------
        `list[ui.Item]`
            Empty by default. Only navigation belongs here; an action
            belongs in a select.
        """
        return []

    def build_items(self) -> list[ui.Item]:
        """
        Assemble the section select, the panel's components, and the
        control row.

        Returns
        -------
        `list[ui.Item]`
            Every component, in row order.
        """
        items: list[ui.Item] = []

        if self._section is None:
            items.append(
                LabelledSelect(
                    icons       = self._icons,
                    rows        = list(AdminSection),
                    on_click    = self._view.go_section,
                    placeholder = "Jump to a section...",
                    row         = self.SECTION_ROW,
                ),
            )

        items.extend(self.build_controls())
        items.extend(self._build_control_row())
        return items

    def _build_control_row(self) -> list[ui.Item]:
        """Back or Close, then Refresh, then whatever the page adds."""
        items: list[ui.Item] = [self._leave_button()]

        items.append(
            CallbackButton(
                on_click = self._view.refresh,
                emoji    = self._icons.get_ui("rotate_ccw"),
                label    = "Refresh",
                row      = self.CONTROL_ROW,
            ),
        )
        items.extend(self.build_navigation())
        return items

    def _leave_button(self) -> ui.Item:
        """Close on the hub, Back everywhere else."""
        if self._section is None:
            return ExitButton(
                icons = self._icons,
                label = "Close",
                row   = self.CONTROL_ROW,
            )

        return CallbackButton(
            on_click = self._view.go_back,
            emoji    = self._icons.get_ui("arrow_left_line"),
            label    = "Back",
            row      = self.CONTROL_ROW,
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _button(
        self,
        label:    str,
        icon:     str,
        on_click,
        row:      int,
        style:    ButtonStyle = ButtonStyle.secondary,
        disabled: bool = False,
    ) -> CallbackButton:
        """Build one action button, for subclasses that have several."""
        button = CallbackButton(
            on_click = on_click,
            emoji    = self._icons.get_ui(icon),
            label    = label,
            style    = style,
            row      = row,
        )
        button.disabled = disabled
        return button
