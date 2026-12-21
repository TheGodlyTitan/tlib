from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Interaction,
    TextStyle,
    ui,
)

from lib.enums import Currency

from api.payments import AmountNotANumberError

from .generics import BaseModal
from .helpers import currency_options

if TYPE_CHECKING:
    from collections.abc import (
        Awaitable,
        Callable,
        Sequence,
    )
    import discord
    from bot.icons import IconRegistry

    type SubmitCallback = Callable[
        [Interaction, Currency, str],
        Awaitable[None],
    ]
    """Handles a submitted payment: the currency and the typed amount."""


__all__ = (
    "PaymentModal",
    "parse_amount",
)


def parse_amount(typed: str) -> int:
    """
    Read a whole number out of what a player typed.

    Thousands separators and stray spaces are stripped first, because
    players type `1,000` and `1 000` for a figure a text input shows no
    hint about. A leading sign parses, which is deliberate: `-500`
    reaches `PaymentsService` as a negative and is refused for being below
    `min_amount`, naming the range rather than the character.

    Parameters
    ----------
    typed : `str`
        The raw field value.

    Returns
    -------
    `int`
        The amount.

    Raises
    ------
    `AmountNotANumberError`
        If what is left is not a whole number.
    """
    cleaned = typed.strip().replace(",", "").replace(" ", "")

    try:
        return int(cleaned)
    except ValueError:
        raise AmountNotANumberError(typed.strip()) from None


class PaymentModal(BaseModal, title="Send Payment"):
    """
    Picks a currency and an amount to send to one player.

    The recipient is not on the form. `/pay` already took them as its
    one parameter, which is where Discord's own user picker lives, and
    the modal is built per open so the player named there is captured
    in the submit callback rather than retyped.

    Why the currencies come from config here
    ----------------------------------------
    Only the transferable ones are offered. The command's previous
    `@app_commands.choices` had to list all nine, because a decorator
    is resolved at class definition and the config arrives with the
    instance. A modal is constructed per open, so the list is the live
    one and a player cannot pick a currency that will be refused.

    `PaymentsService` checks it anyway. The options are what Discord offers
    rather than what it guarantees to submit, and the config can change
    while a modal sits open.

    Nothing is parsed here
    ----------------------
    `on_submit` hands the typed amount over as text. `Modal.on_error`
    is not the cog's handler, so a refusal raised on this side would
    render as an internal error; the cog parses inside the same `try`
    that catches every other refusal. See `PaymentsCommands._submit`.
    """

    currency = ui.Label(
        text      = "Currency",
        component = ui.Select(
            custom_id   = "pay_currency",
            placeholder = "Select a currency...",
            min_values  = 1,
            max_values  = 1,
            options     = [],
        ),
    )

    amount = ui.Label(
        text      = "Amount",
        component = ui.TextInput(
            custom_id   = "pay_amount",
            style       = TextStyle.short,
            required    = True,
            max_length  = 13,
            placeholder = "100",
        ),
    )

    def __init__(
        self,
        icons:        IconRegistry,
        recipient:    discord.User | discord.Member,
        transferable: Sequence[Currency],
        bounds:       tuple[int, int],
        on_submit:    SubmitCallback,
    ) -> None:
        super().__init__()

        self._on_submit = on_submit

        minimum, maximum = bounds
        name             = recipient.display_name

        self.title = f"Pay {name}"[:45]
        self.amount.description = f"Between {minimum:,} and {maximum:,}."
        self.currency.component.options = currency_options(
            icons, transferable, self._default(transferable),
        )

    # ── Setup ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _default(transferable: Sequence[Currency], /) -> Currency:
        """
        Pick the currency the select opens on, preferring coins.

        Coins are what a player earns by playing, so they are what a
        payment usually moves. A config that does not allow them opens
        on whatever it lists first rather than on nothing, which would
        cost the common case a click for no reason.

        Parameters
        ----------
        transferable : `Sequence[Currency]`
            The currencies a player may send, in config order. At least
            one, which `PaymentsAPIConfig` guarantees.

        Returns
        -------
        `Currency`
            Coins if they are transferable, otherwise the first entry.
        """
        if Currency.COIN in transferable:
            return Currency.COIN

        return transferable[0]

    # ── Submit ────────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        currency = Currency(self.currency.component.values[0])
        typed    = self.amount.component.value

        await self._on_submit(interaction, currency, typed)
