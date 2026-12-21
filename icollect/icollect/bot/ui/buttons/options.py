from __future__ import annotations
from typing import TYPE_CHECKING

from .generics import (
    CallbackButton,
    ModalButton,
)

if TYPE_CHECKING:
    from discord import ui
    from bot.icons import IconRegistry
    from ..types import ButtonCallback


__all__ = (
    "OptionsButton",
    "ResetButton",
    "SummaryButton",
)


class OptionsButton(ModalButton):
    """
    Opens a page's filter and sort modal.

    The modal is built by the page and handed over already populated, so
    this button neither knows nor asks what is in it.

    Parameters
    ----------
    modal : `ui.Modal`
        The populated filter and sort modal to open.
    icons : `IconRegistry`
        Resolves the button emoji.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        modal: ui.Modal,
        icons: IconRegistry,
        row:   int | None = None,
    ) -> None:
        super().__init__(
            modal = modal,
            emoji = icons.get_ui("settings"),
            label = "Options",
            row   = row,
        )


class ResetButton(CallbackButton):
    """
    Clears the current page's filters and sort order.

    Each page decides what its defaults are, so this button only reports
    the click. Pages add it only when the options are not already the
    defaults, so its presence tells the user something is filtered.

    Parameters
    ----------
    on_click : `ButtonCallback`
        Called with the interaction when the button is clicked.
    icons : `IconRegistry`
        Resolves the button emoji.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        on_click: ButtonCallback,
        icons:    IconRegistry,
        row:      int | None = None,
    ) -> None:
        super().__init__(
            on_click = on_click,
            emoji    = icons.get_ui("rotate_ccw"),
            label    = "Reset",
            row      = row,
        )


class SummaryButton(CallbackButton):
    """
    Opens the summary for the expansion being browsed.

    Parameters
    ----------
    on_click : `ButtonCallback`
        Called with the interaction when the button is clicked.
    icons : `IconRegistry`
        Resolves the button emoji.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        on_click: ButtonCallback,
        icons:    IconRegistry,
        row:      int | None = None,
    ) -> None:
        super().__init__(
            on_click = on_click,
            emoji    = icons.get_ui("summary"),
            label    = "Summary",
            row      = row,
        )
