from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    SelectOption,
    ui,
)

if TYPE_CHECKING:
    from typing import Sequence
    from discord import Interaction
    from bot.icons import IconRegistry
    from ..types import (
        LabelledOption,
        ItemCallback,
    )


__all__ = (
    "MAX_SELECT_OPTIONS",
    "LabelledSelect",
    "RowSelect",
)


# Discord's hard limit on the options one select may carry. A platform
# fact rather than a choice, which is why the clamp lives here and not
# in whichever feature noticed it first.
MAX_SELECT_OPTIONS = 25


class RowSelect[T](ui.Select):
    """
    Base for a select that picks one row out of a sequence.

    Every select in the project was the same four methods: stash the
    rows and the callback, pass the standard five arguments up, build
    one option per row, resolve the chosen value back to its row, and
    hand that row to the callback. Only the option-building differed.
    So only the option-building is left to subclasses: supply `_option`
    and nothing else.

    Resolving the choice
    --------------------
    Discord returns the `value` string of whatever was picked, not the
    object. Rather than each subclass writing `next(r for r in rows if
    r.<some id> == values[0])` against whichever field it used as the
    value — six spellings of one lookup, each able to disagree with its
    own `_option` — the map is built as the options are, so the value
    and the row it resolves to come from the same line.

    Single-select
    -------------
    `min_values` and `max_values` are both one. Nothing in the project
    picks several rows at once, and a multi-select would resolve to a
    list rather than a row, which is a different callback shape. A
    control that needs one is not this class.

    Empty rows
    ----------
    A select must carry at least one option even when disabled, so a
    subclass that can be handed nothing sets `EMPTY_LABEL` to the text
    that stands in. Left `None`, an empty row set builds an empty
    select, which is what a page that never renders one wants.
    """

    PLACEHOLDER = "Select an option..."
    EMPTY_LABEL: str | None = None

    def __init__(
        self,
        icons:       IconRegistry,
        rows:        Sequence[T],
        on_click:    ItemCallback[T],
        placeholder: str | None = None,
        row:         int | None = None,
    ) -> None:
        self._icons    = icons
        self._rows     = rows
        self._on_click = on_click
        self._by_value: dict[str, T] = {}

        super().__init__(
            placeholder = placeholder or self.PLACEHOLDER,
            min_values  = 1,
            max_values  = 1,
            options     = self._build_options(),
            row         = row,
            disabled    = not rows and self.EMPTY_LABEL is not None,
        )

    # ── Options ───────────────────────────────────────────────────────────────

    def _option(self, row: T, /) -> SelectOption:
        """
        Render one row as an option.

        Parameters
        ----------
        row : `T`
            The row to render.

        Returns
        -------
        `SelectOption`
            Its option. The `value` is what comes back on a pick, so it
            has to identify the row uniquely within the page.
        """
        raise NotImplementedError

    def _build_options(self) -> list[SelectOption]:
        """
        Build one option per row, recording what each value resolves to.

        Returns
        -------
        `list[SelectOption]`
            The options, clamped to `MAX_SELECT_OPTIONS`.
        """
        if not self._rows and self.EMPTY_LABEL is not None:
            return [SelectOption(label=self.EMPTY_LABEL, value="none")]

        options = []
        for row in self._rows[:MAX_SELECT_OPTIONS]:
            option = self._option(row)
            self._by_value[str(option.value)] = row
            options.append(option)

        return options

    # ── Selection ─────────────────────────────────────────────────────────────

    async def callback(self, interaction: Interaction) -> None:
        """
        Resolve what was picked and hand the row to the callback.

        A value with no row behind it is acknowledged and dropped. The
        payload Discord returns is whatever the client submitted, so a
        forged or stale value reaches here as readily as a real one, and
        the map only holds what this select actually offered. Dropping
        it leaves the page as it is, which is recoverable; the
        `next(...)` each select used to write for itself raised instead.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the pick arrived on.
        """
        row = self._by_value.get(self.values[0]) if self.values else None

        if row is None:
            await interaction.response.defer()
            return

        await self._on_click(interaction, row)


class LabelledSelect[T: LabelledOption](RowSelect[T]):
    """
    Picks one member of a set that describes its own options.

    For a row that already carries its label, its summary and its icon
    key — the admin panel's sections, its analytics scopes and its
    moderation actions all do. Three selects spelled this identically
    and differed only in which enum they iterated and what their
    placeholder said, so both are arguments now.

    Takes its rows rather than iterating the enum itself, which is what
    lets this live in `icollect/bot/ui` at all: the enums it serves
    belong to the cog, and a component reaching back into a cog for a
    type would point the dependency the wrong way.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each option's icon from its `icon` key.
    rows : `Sequence[T]`
        The members to offer, in the order they should read.
    on_click : `ItemCallback[T]`
        Called with the interaction and the member that was picked.
    current : `T` | `None`
        The member already in effect, marked as the default so the
        select opens showing where the reader is. `None` marks none.
    placeholder : `str` | `None`
        Prompt text. Falls back to `PLACEHOLDER`.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons:       IconRegistry,
        rows:        Sequence[T],
        on_click:    ItemCallback[T],
        current:     T | None   = None,
        placeholder: str | None = None,
        row:         int | None = None,
    ) -> None:
        self._current = current

        super().__init__(
            icons       = icons,
            rows        = rows,
            on_click    = on_click,
            placeholder = placeholder,
            row         = row,
        )

    def _option(self, row: T, /) -> SelectOption:
        return SelectOption(
            label       = row.label,
            value       = row.value,
            description = row.summary,
            emoji       = self._icons.get_ui(row.icon),
            default     = row is self._current,
        )
