from __future__ import annotations
from typing import TYPE_CHECKING

from discord import SelectOption

from .generics import RowSelect

if TYPE_CHECKING:
    from typing import Sequence


__all__ = (
    "ExtensionSelect",
    "PoolSelect",
)


class PoolSelect(RowSelect[str]):
    """
    Picks one configured draw pool.

    Used by two panels for two purposes — reporting on a pool and
    rolling it — so it takes its placeholder from the caller rather
    than naming either.
    """

    PLACEHOLDER = "Select a pool..."
    EMPTY_LABEL = "No pools configured"

    def _option(self, row: str, /) -> SelectOption:
        return SelectOption(
            label = row,
            value = row,
            emoji = self._icons.get_ui("package_open"),
        )


class ExtensionSelect(RowSelect["tuple[str, bool]"]):
    """
    Picks an extension, for whichever job the caller is offering.

    Serves both the toggle and the reload, which is why the placeholder
    and the callback come from the caller: the option list is the same
    either way, and a second class would be the same options under a
    different name.

    Rows are name and state pairs rather than a mapping, because a row
    is what comes back on a pick and the handler wants both halves. The
    caller passes `extensions.items()`.

    Each option carries the extension's current state as its emoji and
    in its description, so the switch reads as a switch before anything
    is chosen. `IconRegistry.get_toggle` resolves it, which is the same
    call the controls embed makes, so a row and its option cannot
    disagree.
    """

    PLACEHOLDER = "Toggle an extension..."
    EMPTY_LABEL = "No switches available"

    def _option(self, row: tuple[str, bool], /) -> SelectOption:
        name, enabled = row
        return SelectOption(
            label       = name.title(),
            value       = name,
            description = "Enabled" if enabled else "Disabled",
            emoji       = self._icons.get_toggle(enabled),
        )
