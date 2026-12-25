from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from discord import (
    SelectOption,
    ui,
)

from bot.embeds import duration

from .generics import RowSelect

if TYPE_CHECKING:
    from discord import Interaction
    from bot.icons import IconRegistry
    from api.collection import CopyHolding
    from api.grading import GradingBoard, GradingSlot
    from ..types import ItemCallback


__all__ = (
    "GradingSlotSelect",
    "GradeCopySelect",
    "SlotAction",
)


@dataclass(frozen=True, slots=True)
class SlotAction:
    """
    What picking one option on the board means.

    The payload `GradingSlotSelect` reports, rather than the slot
    itself: an empty slot has no submission to hand back, and a filled
    one can mean two different things depending on whether its wait is
    over. Reporting the decision keeps the view from re-deriving it
    from a slot the board may have rebuilt since.

    Attributes
    ----------
    slot : `GradingSlot` | `None`
        The submission picked, or None for an empty slot.
    """

    slot: GradingSlot | None

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def is_add(self) -> bool:
        """Whether the player picked an empty slot, to send a card."""
        return self.slot is None

    @property
    def is_claim(self) -> bool:
        """Whether the player picked a slot whose wait is over."""
        return self.slot is not None and self.slot.is_finished

    @property
    def is_cancel(self) -> bool:
        """Whether the player picked a slot still at the grader."""
        return self.slot is not None and not self.slot.is_finished


class GradingSlotSelect(ui.Select):
    """
    One option per slot, each acting on the slot it names.

    Option *n* acts on slot *n*, which is the board's own rule and the
    reason this is rebuilt on every render rather than configured
    once: what an option *does* is read off that slot's current
    state — Add Card when empty, Cancel Card while running, Claim Card
    once finished.

    Not a `RowSelect`
    -----------------
    `RowSelect` maps one option per row of a sequence, and this maps
    one option per *slot*, of which there are `capacity` and only some
    hold a row. The empty ones carry no object to resolve back to, so
    the value is the slot's position and the payload is a `SlotAction`
    describing what was picked.

    The option count is bounded by `api.grading.slots`, which
    `ICollectConfig` holds at or below Discord's 25-option limit — so
    nothing here clamps, and a board too large to draw fails at config
    load instead.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves each option's emoji.
    board : `GradingBoard`
        The board being drawn. Its slots fill the options, and its free
        count supplies the rest.
    on_click : `ItemCallback[SlotAction]`
        Called with the interaction and what the pick means.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        board:    GradingBoard,
        on_click: ItemCallback[SlotAction],
        row:      int | None = None,
    ) -> None:
        self._icons    = icons
        self._board    = board
        self._on_click = on_click
        self._by_value: dict[str, SlotAction] = {}

        super().__init__(
            placeholder = "Pick a slot...",
            min_values  = 1,
            max_values  = 1,
            options     = self._build_options(),
            row         = row,
        )

    # ── Options ───────────────────────────────────────────────────────────────

    def _build_options(self) -> list[SelectOption]:
        """
        Build one option per slot, filled ones first.

        Recording what each value resolves to as the options are built,
        so the value and the action it means come from the same line.

        Returns
        -------
        `list[SelectOption]`
            One option per slot, which is `capacity` of them.
        """
        board   = self._board
        options: list[SelectOption] = []

        for index, slot in enumerate(board.slots, start=1):
            options.append(self._filled_option(index, slot))

        for index in range(board.live + 1, board.capacity + 1):
            options.append(self._empty_option(index))

        return options

    def _filled_option(self, index: int, slot: GradingSlot) -> SelectOption:
        """Render a slot holding a submission, running or ready."""
        icons = self._icons
        value = str(index)

        self._by_value[value] = SlotAction(slot=slot)

        if slot.is_finished:
            return SelectOption(
                label       = f"Slot {index} — Claim Card",
                value       = value,
                description = f"{slot.card.name} (#{slot.tag}) is graded",
                emoji       = icons.get_ui("package_open"),
            )

        return SelectOption(
            label       = f"Slot {index} — Cancel Card",
            value       = value,
            description = f"{slot.card.name} (#{slot.tag}) is being graded",
            emoji       = icons.get_ui("trash"),
        )

    def _empty_option(self, index: int) -> SelectOption:
        """Render a slot with nothing in it."""
        value = str(index)

        self._by_value[value] = SlotAction(slot=None)

        return SelectOption(
            label       = f"Slot {index} — Add Card",
            value       = value,
            description = "Send a copy to be graded",
            emoji       = self._icons.get_ui("image_plus"),
        )

    # ── Selection ─────────────────────────────────────────────────────────────

    async def callback(self, interaction: Interaction) -> None:
        """
        Resolve what was picked and hand the action to the callback.

        A value with no action behind it is acknowledged and dropped,
        the way `RowSelect` drops one: the payload Discord returns is
        whatever the client submitted, so a forged or stale value
        arrives here as readily as a real one, and the map only holds
        what this select actually offered.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the pick arrived on.
        """
        action = self._by_value.get(self.values[0]) if self.values else None

        if action is None:
            await interaction.response.defer()
            return

        await self._on_click(interaction, action)


class GradeCopySelect(RowSelect["CopyHolding"]):
    """
    Sends one copy to the grader, from the page the copy is shown on.

    A select rather than a button, because the copy page's row is the
    binder's and grading is a guest on it: a fifth button would sit in
    the navigation it does not belong to, where discord.py gives a
    select a row of its own. It is also where the next action on a
    copy goes — showcasing, trading, listing — each one more option
    rather than one more button on a row that holds five.

    Carries its holding so the pick needs no lookup and no tag has to
    be typed, which is the whole of what this control buys over the
    board's own modal.

    One option, and it carries the quote
    ------------------------------------
    The label is the verb and the description is what it costs and how
    long it takes, resolved from the print's rarity before the select
    exists. A player comparing two copies reads both figures without
    picking anything, and both are named once more inside the
    confirmation. They are a price and never a promise: whether the
    submission can actually be made is the service's answer, and only
    the pick can ask for it.

    A `RowSelect` over the one holding, so the value is the copy's tag
    and a stale pick is dropped rather than acted on, the way every
    other select in the project drops one.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the option's emoji.
    holding : `CopyHolding`
        The copy this control was shown against.
    cost : `int`
        What grading it costs.
    currency : `str`
        What that is paid in, as a label.
    seconds : `int`
        How long the submission takes.
    on_click : `ItemCallback[CopyHolding]`
        Called with the interaction and the holding when picked.
    row : `int` | `None`
        Component row placement.
    """

    PLACEHOLDER = "Pick an action..."

    def __init__(
        self,
        icons:    IconRegistry,
        holding:  CopyHolding,
        cost:     int,
        currency: str,
        seconds:  int,
        on_click: ItemCallback[CopyHolding],
        row:      int | None = None,
    ) -> None:
        # Read by `_option`, which `RowSelect.__init__` calls, so both
        # are set before the options are built.
        self._cost     = cost
        self._currency = currency
        self._seconds  = seconds

        super().__init__(
            icons    = icons,
            rows     = [holding],
            on_click = on_click,
            row      = row,
        )

    def _option(self, row: CopyHolding, /) -> SelectOption:
        wait = duration(self._seconds)

        return SelectOption(
            label       = "Grade",
            value       = row.copy.tag,
            description = f"{self._cost:,} {self._currency} · {wait}",
            emoji       = self._icons.get_ui("layers"),
        )
