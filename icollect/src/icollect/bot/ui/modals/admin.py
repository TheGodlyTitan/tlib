from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    SelectOption,
    TextStyle,
    ui,
)

from lib.enums import Currency

from .generics import CallbackModal
from .helpers import (
    currency_options,
    confirm_field,
    CONFIRMATION,
    whole_number,
    confirmed,
)

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from ..types import ItemCallback


__all__ = (
    "SimulationRequest",
    "PlayerIdModal",
    "SimulateModal",
    "BalanceChange",
    "DeleteRequest",
    "BalanceModal",
    "DeleteModal",
    "BanModal",
    "XpModal",
)


# ── Player lookup ─────────────────────────────────────────────────────────────

class PlayerIdModal(CallbackModal[int | None], title="Inspect by ID"):
    """
    Looks a player up by raw Discord ID.

    The case `PlayerSelect` cannot serve: a user who has left every guild
    the bot is in, or one whose account was purged, is still a row in the
    ban table and still a player id in the draw log — and those are
    exactly the IDs an admin most needs to look up.

    A non-numeric entry is reported rather than silently dropped. A modal
    cannot reject a value and reopen itself, so the callback is handed
    None and the page says what was wrong, which is recoverable.
    """

    player_id = ui.Label(
        text        = "Discord User ID",
        description = "The raw snowflake — 17 to 20 digits.",
        component   = ui.TextInput(
            custom_id   = "player_id_input",
            style       = TextStyle.short,
            required    = True,
            min_length  = 15,
            max_length  = 20,
            placeholder = "300011770540589058",
        ),
    )

    def _read(self) -> int | None:
        return whole_number(self.player_id.component.value)


# ── Balance ───────────────────────────────────────────────────────────────────

type BalanceChange = tuple[Currency, int] | None
"""The currency to move and the signed amount, or None if unparseable."""


class BalanceModal(CallbackModal[BalanceChange], title="Adjust Balance"):
    """
    Credits or debits one currency by a signed amount.

    Signed rather than a grant field plus a deduct field: an admin
    correcting a mistake is as common as rewarding someone, and two
    fields would mean two paths through the same repository call.

    The amount is deliberately not an absolute target. "Set to 500" hides
    what changed from the log line and from the admin doing it; `+500`
    states the intent, and the result reports the before and after.
    """

    currency = ui.Label(
        text      = "Currency",
        component = ui.Select(
            custom_id   = "currency_select",
            placeholder = "Select a currency...",
            min_values  = 1,
            max_values  = 1,
            options     = [],
        ),
    )

    amount = ui.Label(
        text        = "Amount",
        description = "Signed — 500 credits, -500 debits. Clamped at zero.",
        component   = ui.TextInput(
            custom_id   = "amount_input",
            style       = TextStyle.short,
            required    = True,
            max_length  = 12,
            placeholder = "+500",
        ),
    )

    def __init__(
        self,
        icons:     IconRegistry,
        on_submit: ItemCallback[BalanceChange],
    ) -> None:
        super().__init__(on_submit)

        self.currency.component.options = currency_options(
            icons, list(Currency),
        )

    def _read(self) -> BalanceChange:
        """
        Parse the pair, or None if either half is unusable.

        `int` accepts a leading sign, so `+500` and `-500` both parse;
        anything else is a typo the page reports rather than guesses at.
        """
        selected = self.currency.component.values
        if not selected:
            return None

        try:
            amount = int(self.amount.component.value.strip())
        except ValueError:
            return None

        return Currency(selected[0]), amount


# ── Experience ────────────────────────────────────────────────────────────────

class XpModal(CallbackModal[int | None], title="Set XP"):
    """
    Sets a player's total XP to an exact value.

    Absolute rather than signed, unlike the balance modal, because the
    thing an admin wants to control here is the level — and the level is
    derived from total XP, so placing a player at a level means naming
    the XP that resolves to it.
    """

    amount = ui.Label(
        text        = "Total XP",
        description = "An exact, non-negative total. Sets the level with it.",
        component   = ui.TextInput(
            custom_id   = "xp_input",
            style       = TextStyle.short,
            required    = True,
            max_length  = 12,
            placeholder = "12500",
        ),
    )

    def _read(self) -> int | None:
        return whole_number(self.amount.component.value)


# ── Bans ──────────────────────────────────────────────────────────────────────

class BanModal(CallbackModal[str], title="Ban Player"):
    """
    Records a ban with its reason.

    The reason is required because `banned_players.reason` is non-null and
    because a ban nobody can explain later is a ban nobody can review.
    Re-banning an already-banned ID revises the reason, which is the
    supported way to correct one.
    """

    reason = ui.Label(
        text        = "Reason",
        description = "Stored on the ban record and shown to other admins.",
        component   = ui.TextInput(
            custom_id   = "reason_input",
            style       = TextStyle.paragraph,
            required    = True,
            min_length  = 3,
            max_length  = 500,
            placeholder = "Automating draws with a self-bot.",
        ),
    )

    def _read(self) -> str:
        return self.reason.component.value.strip()


# ── Deletion ──────────────────────────────────────────────────────────────────

type DeleteRequest = bool | None
"""
Whether to purge rather than soft-delete, or None if unconfirmed.

Three states because there are three outcomes: purge, soft-delete, and
the admin failing the confirmation. Collapsing the last into either of
the first two is how an unconfirmed purge happens.
"""

class DeleteModal(CallbackModal[DeleteRequest], title="Delete Account"):
    """
    Deletes an account, soft by default and permanently on request.

    Replaces the two buttons and the arm-then-fire gesture this used to
    take. The old Purge button armed on the first press and fired on the
    second, which meant the dangerous action was two presses of a button
    whose label had changed in between. A modal states the choice and the
    consequence on one screen, and the typed word is a confirmation that
    cannot be produced by pressing the same thing twice.

    A permanent deletion is irreversible, so the permanence select
    defaults to the soft path: an admin who opens this and submits
    without reading has soft-deleted a restorable account.
    """

    permanence = ui.Label(
        text        = "Permanence",
        description = "A soft delete is restorable. A purge is not.",
        component   = ui.Select(
            custom_id  = "permanence_select",
            min_values = 1,
            max_values = 1,
            options    = [
                SelectOption(
                    label       = "Soft delete",
                    value       = "soft",
                    description = "Restorable until the retention sweep.",
                    default     = True,
                ),
                SelectOption(
                    label       = "Permanent purge",
                    value       = "permanent",
                    description = "Copies, balances, level and pity are gone.",
                ),
            ],
        ),
    )

    confirm = confirm_field(f"Type {CONFIRMATION} to carry this out.")

    def _read(self) -> DeleteRequest:
        """Parse the pair, or None if the confirmation does not match."""
        if not confirmed(self.confirm.component.value):
            return None

        selected = self.permanence.component.values
        return bool(selected) and selected[0] == "permanent"


# ── Simulation ────────────────────────────────────────────────────────────────

type SimulationRequest = tuple[str, int] | None
"""The pool to roll and how many rolls, or None if unparseable."""


class SimulateModal(
    CallbackModal[SimulationRequest],
    title = "Simulate Draws",
):
    """
    Names the pool and the number of rolls for a dry run.

    Both in one modal rather than a select then a modal: the two values
    are meaningless apart, and splitting them would put a half-specified
    run in the view's state between the two steps.
    """

    pool = ui.Label(
        text      = "Pool",
        component = ui.Select(
            custom_id   = "pool_select",
            placeholder = "Select a pool...",
            min_values  = 1,
            max_values  = 1,
            options     = [],
        ),
    )

    rolls = ui.Label(
        text        = "Rolls",
        description = "How many draws to simulate. Capped at 100,000.",
        component   = ui.TextInput(
            custom_id   = "rolls_input",
            style       = TextStyle.short,
            required    = True,
            max_length  = 7,
            placeholder = "10000",
        ),
    )

    def __init__(
        self,
        icons:     IconRegistry,
        pool_ids:  Sequence[str],
        on_submit: ItemCallback[SimulationRequest],
    ) -> None:
        super().__init__(on_submit)

        self.pool.component.options = [
            SelectOption(
                label = pool_id,
                value = pool_id,
                emoji = icons.get_ui("package_open"),
            )
            for pool_id in pool_ids
        ] or [SelectOption(label="No pools configured", value="none")]

    def _read(self) -> SimulationRequest:
        """Parse the pair, or None if either half is unusable."""
        selected = self.pool.component.values
        raw      = self.rolls.component.value.strip()

        if not selected or selected[0] == "none" or not raw.isdigit():
            return None

        return selected[0], int(raw)
