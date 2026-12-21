from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    RadioGroupOption,
    SelectOption,
    TextStyle,
    Interaction,
    ui,
)

from lib.enums import (
    CardRarity,
    CopyGrade,
)

from ...selects import MAX_SELECT_OPTIONS
from ...modals import rarity_options

from .options import BinderOptions
from .filter  import (
    BinderPrints,
    BinderFilter,
)
from .order   import BinderOrder

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.collection import CopyHolding
    from ...types import ItemCallback


__all__ = (
    "OptionsModal",
)


class OptionsModal(ui.Modal, title="Binder Options"):
    """
    Filter, search and sort options for the copies table.

    Discord allows five components in a modal, which is exactly the
    budget: the search field, rarity, grade, prints and the order. A
    sixth dimension would have to displace one of these, which is the
    reason name and tag share a field.

    Every select is populated from the copies the player actually
    holds, the way the card catalog's modal populates from the cards on
    screen, so the modal cannot offer a filter that matches nothing. A
    player with no graded copies is not offered a grade filter at all.

    Built fresh per open and holds no reference to the view; the chosen
    options leave by the submit callback.
    """

    search = ui.Label(
        text        = "Name or Tag",
        description = "Part of a card's name, or a whole tag.",
        component   = ui.TextInput(
            custom_id  = "search_input",
            style      = TextStyle.short,
            required   = False,
            max_length = 100,
        ),
    )

    rarity_filter = ui.Label(
        text      = "Rarity",
        component = ui.Select(
            custom_id   = "rarity_select",
            placeholder = "Filter by rarity...",
            min_values  = 0,
            max_values  = MAX_SELECT_OPTIONS,
            required    = False,
            options     = [],
        ),
    )

    grade_filter = ui.Label(
        text      = "Grade",
        component = ui.Select(
            custom_id   = "grade_select",
            placeholder = "Filter by grade...",
            min_values  = 0,
            max_values  = MAX_SELECT_OPTIONS,
            required    = False,
            options     = [],
        ),
    )

    print_filter = ui.Label(
        text      = "Prints",
        component = ui.Select(
            custom_id   = "print_select",
            placeholder = "Any print...",
            min_values  = 0,
            max_values  = 1,
            required    = False,
            options     = [
                SelectOption(label=kind.value, value=kind.name)
                for kind in BinderPrints
            ],
        ),
    )

    order = ui.Label(
        text      = "Order By",
        component = ui.RadioGroup(
            custom_id = "order_select",
            required  = True,
            options   = [
                RadioGroupOption(label=order.value, value=order.value)
                for order in BinderOrder
            ],
        ),
    )

    def __init__(
        self,
        icons:           IconRegistry,
        rows:            Sequence[CopyHolding],
        current_options: BinderOptions,
        on_submit:       ItemCallback[BinderOptions | None],
    ) -> None:
        super().__init__()

        self._icons     = icons
        self._rows      = rows
        self._options   = current_options
        self._on_submit = on_submit

        self._setup_search()
        self._setup_rarity_filter()
        self._setup_grade_filter()
        self._setup_print_filter()
        self._setup_order()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _setup_search(self) -> None:
        self.search.component.default = self._options.filters.search or ""

    def _setup_rarity_filter(self) -> None:
        """
        Offer the rarities the player holds, scarcest first.

        Ordered by the set's configured chance, which is the order
        `CardCatalogOrder` sorts a rarity list by and the order a
        pull-rate table reads in. Scarcest first here rather than
        commonest, because a collector scanning their own binder is
        looking for the good ones.
        """
        chances: dict[CardRarity, float] = {}

        for row in self._rows:
            card = row.card
            chances[card.rarity] = card.set.chance_of(card.rarity)

        ordered = sorted(chances, key=chances.get)

        self._apply(
            self.rarity_filter,
            rarity_options(
                self._icons, ordered,
                active = self._options.filters.rarities,
            ),
        )

    def _setup_grade_filter(self) -> None:
        """
        Offer the grades the player's copies actually carry.

        Ungraded is one of them, as `CopyGrade.UNGRADED`, because that is
        how the filter and the icon registry both read a null grade.
        Grades read highest first, which is how a grading scale is
        quoted.

        A player whose copies all carry the same grade — which, until
        grading ships, is every player — is offered no grade filter at
        all. The catalog's modal drops its set filter on the same rule:
        a control that cannot change what is on screen.
        """
        active  = self._options.filters.grades
        present = {
            row.copy.grade or CopyGrade.UNGRADED for row in self._rows
        }

        if len(present) < 2:
            self.remove_item(self.grade_filter)
            return

        ordered = sorted(present, key=lambda grade: grade.value, reverse=True)

        self._apply(
            self.grade_filter,
            [
                SelectOption(
                    label   = self._grade_label(grade),
                    value   = grade.name,
                    emoji   = self._icons.get_grade(grade),
                    default = grade in active,
                )
                for grade in ordered
            ],
        )

    @staticmethod
    def _grade_label(grade: CopyGrade, /) -> str:
        """
        Name a grade as a filter option.

        `CopyGrade.UNGRADED.label` reads "None", which in a list of grades
        says nothing about the copy; it is the absence of a grade, so it
        says so.
        """
        if grade is CopyGrade.UNGRADED:
            return "Ungraded"
        return f"{grade.label} ({grade.value:g})"

    def _setup_print_filter(self) -> None:
        current = self._options.filters.prints

        for option in self.print_filter.component.options:
            option.default = option.value == current.name

    def _setup_order(self) -> None:
        current = self._options.order.value

        for option in self.order.component.options:
            option.default = option.value == current

    def _apply(self, label: ui.Label, options: list[SelectOption]) -> None:
        """
        Fill a select with options, or drop it when there are none.

        Parameters
        ----------
        label : `ui.Label`
            The labelled select to populate.
        options : `list[SelectOption]`
            The options to offer. Empty removes the control entirely —
            Discord rejects a select with no options, and an empty
            filter is nothing for the player to act on anyway.
        """
        if not options:
            self.remove_item(label)
            return

        trimmed = options[:MAX_SELECT_OPTIONS]
        label.component.options    = trimmed
        label.component.max_values = len(trimmed)

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        prints = self.print_filter.component.values
        search = self.search.component.value.strip()

        await self._on_submit(
            interaction,
            BinderOptions(
                filters = BinderFilter(
                    # An emptied field clears that filter rather than
                    # leaving the old value in place, which is what
                    # makes this able to widen as well as narrow.
                    search   = search or None,
                    rarities = frozenset(
                        CardRarity(value)
                        for value in self.rarity_filter.component.values
                    ),
                    grades   = frozenset(
                        CopyGrade[value]
                        for value in self.grade_filter.component.values
                    ),
                    prints   = (
                        BinderPrints[prints[0]]
                        if prints else BinderPrints.ANY
                    ),
                ),
                order = BinderOrder(self.order.component.value),
            ),
        )
