from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    CheckboxGroupOption,
    Interaction,
    ui,
)

from lib.types import PrintID

from ..selects import (
    MAX_SELECT_OPTIONS,
    wish_option,
)
from .generics import (
    CallbackModal,
    BaseModal,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
        Collection,
        Sequence,
    )
    from bot.icons import IconRegistry
    from ..types import ItemCallback
    from api.content import Print

    type EditCallback = Callable[
        [Interaction, list[PrintID], bool],
        Awaitable[None],
    ]


__all__ = (
    "EditWishesModal",
    "WishPrintModal",
)


class WishPrintModal(CallbackModal[list[PrintID]], title="Wishlist"):
    """
    Picks which prints of one card a player wants.

    A checkbox group rather than a radio group or a select, because the
    owner's rule is one wish per print and a card may contribute
    several. Every wishable print is an option, the ones already wished
    for open ticked, and submitting means "these, and no others of this
    card": ticking nothing clears the card.

    That makes one control cover adding, changing and removing, and
    makes a double submit idempotent. It is the same shape
    `RefineModal._setup_contents` uses for the catalog's set filter,
    where `default=` carries current state into the control and the
    submit rebuilds the whole set from `.values`.

    Built fresh per open and holds no reference to a view; the chosen
    prints leave by the submit callback.
    """

    prints = ui.Label(
        text      = "Prints",
        component = ui.CheckboxGroup(
            custom_id = "wishlist_prints",
            required  = False,
            options   = [],
        ),
    )

    def __init__(
        self,
        card_name: str,
        prints:    Sequence[Print],
        wished:    Collection[PrintID],
        on_submit: ItemCallback[list[PrintID]],
    ) -> None:
        super().__init__(on_submit)

        self.title = f"Wishlist - {card_name}"[:45]
        self.prints.component.options = self._build_options(prints, wished)

    # ── Setup ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _build_options(
        prints: Sequence[Print],
        wished: Collection[PrintID],
    ) -> list[CheckboxGroupOption]:
        """
        One checkbox per print, ticked where the player already wants
        it.

        The primary print has no variant label, so it is named for what
        it is rather than left blank.

        Parameters
        ----------
        prints : `Sequence[Print]`
            The wishable prints of one card, in print order.
        wished : `Collection[PrintID]`
            Which of them the player already wants.

        Returns
        -------
        `list[CheckboxGroupOption]`
            The options, clamped to Discord's per-group limit.
        """
        options = [
            CheckboxGroupOption(
                label   = print_.variant or "Standard",
                value   = print_.id,
                default = print_.id in wished,
            )
            for print_ in prints
        ]
        return options[:MAX_SELECT_OPTIONS]

    # ── Submit ────────────────────────────────────────────────────────────────

    def _read(self) -> list[PrintID]:
        return [PrintID(value) for value in self.prints.component.values]


class EditWishesModal(BaseModal, title="Edit Wishlist"):
    """
    Drops wishes, by name or the whole list at once.

    The page's half of an edit. Adding and swapping are done from a
    card, where the print picker lists every print of it, so this
    control only ever removes: the select names the wishes to drop, and
    the box drops all of them.

    Why both halves share one submit
    --------------------------------
    A page button cannot be undone and Discord will not confirm one for
    you, which is what a Clear All on the page needed a modal for in the
    first place. Once the modal is open the selection costs nothing to
    carry, and the tick is the confirmation it already was. An untouched
    submit changes nothing and a dismissed modal never reaches
    `on_submit`, so there are two ways to cancel and neither writes.

    A ticked box answers a selection too, which is why it wins rather
    than being refused as a contradiction; `WishlistView` is where that
    is applied.

    The select is `wish_option`, the same option the page's own select
    offers, so a wish reads the same whether it is being opened or
    dropped.

    Built fresh per open and holds no reference to a view; the chosen
    prints and the tick leave by the submit callback.
    """

    wishes = ui.Label(
        text        = "Wishes To Remove",
        description = "Pick nothing to keep them all.",
        component   = ui.Select(
            custom_id   = "wishlist_remove",
            placeholder = "Nothing selected",
            min_values  = 0,
            max_values  = 1,
            required    = False,
            options     = [],
        ),
    )

    clear = ui.Label(
        text      = "Clear Everything",
        component = ui.CheckboxGroup(
            custom_id = "wishlist_clear",
            required  = False,
            options   = [],
        ),
    )

    def __init__(
        self,
        icons:     IconRegistry,
        prints:    Sequence[Print],
        on_submit: EditCallback,
    ) -> None:
        super().__init__()

        self._on_submit = on_submit

        options = [
            wish_option(icons, print_)
            for print_ in prints[:MAX_SELECT_OPTIONS]
        ]
        select  = self.wishes.component

        select.options    = options
        select.max_values = len(options)

        self.clear.component.options = [
            CheckboxGroupOption(
                label = f"Remove all {len(prints)} of my wishes",
                value = "confirm",
            ),
        ]

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        chosen = [PrintID(value) for value in self.wishes.component.values]
        clear  = bool(self.clear.component.values)

        await self._on_submit(interaction, chosen, clear)
