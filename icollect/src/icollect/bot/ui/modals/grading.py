from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    TextStyle,
    ui,
)

from bot.embeds.helpers import duration

from .generics import CallbackModal
from .helpers import (
    confirm_field,
    confirmed,
)

if TYPE_CHECKING:
    from ..types import ItemCallback


__all__ = (
    "ConfirmSubmitModal",
    "CancelGradingModal",
    "SubmitCopyModal",
    "SubmitRequest",
)


# A copy tag is five characters of `ShortCode.CHARSET`. Capping the
# field at its own length is what `confirm_field` does for the
# confirmation word, and for the same reason: a tag cannot be mistyped
# longer than a tag.
TAG_LENGTH = 5

# A cancellation is not a deletion, so it asks for its own word rather
# than the `DELETE` the account and admin modals ask for.
CANCELLATION = "CANCEL"

# Neither is a submission, and it asks for the word naming what it
# does rather than one naming the feature.
SUBMISSION = "GRADE"

# `ui.Label.text` holds 45 characters. The configured currency is one
# word and the usual line runs to about 34, so the clamp only bites on
# a seven-figure cost paid in something called "Advanced Ticket".
LABEL_LIMIT = 45


class SubmitCopyModal(CallbackModal[str], title="Send A Card"):
    """
    Takes the tag of the copy to grade, as free text.

    A typed tag rather than a select, because a select holds 25 options
    and a collection runs to thousands: picking a copy from a list
    needs the binder's filter machinery, which is version 1.3.0 and
    reaches grading from the binder rather than bringing the binder
    here.

    Submitting this does not submit the card
    ----------------------------------------
    The view calls `resolve` on what comes back and opens the confirm
    screen with the quote. The cost comes off the card's rarity, so it
    is not known until the tag is, which is why it cannot be named in
    this modal's own field label the way 1.3.0's can — there the copy
    is already resolved before the modal exists.

    Reports whatever was typed, unparsed. The service decides whether a
    tag names a copy the player may grade, and it has to anyway: a tag
    that looks well-formed can still name a copy committed elsewhere.
    """

    tag = ui.Label(
        text        = "Copy Tag",
        description = "The tag on the copy, from its binder page.",
        component   = ui.TextInput(
            custom_id   = "grading_tag_input",
            style       = TextStyle.short,
            required    = True,
            max_length  = TAG_LENGTH,
            placeholder = "A1B2C",
        ),
    )

    def _read(self) -> str:
        return (self.tag.component.value or "").strip()


class CancelGradingModal(CallbackModal[bool], title="Cancel Grading"):
    """
    Withdraws a submission, once the player types the word.

    The same gesture `DeleteAccountModal` uses, and for the same
    reason: a cancellation spends the submission's cost for nothing,
    and two presses of one button is not a decision a player can be
    said to have made. A typed word states the consequence on one
    screen.

    The field names the cost rather than leaving it to the embed that
    arrives afterwards, because by then the currency is already gone.
    """

    confirm = confirm_field(None, CANCELLATION)

    def __init__(
        self,
        on_submit: ItemCallback[bool],
        *,
        card_name: str,
        cost:      int,
        currency:  str,
    ) -> None:
        super().__init__(on_submit)

        # Safe to write per instance: discord.py deepcopies a modal's
        # class-level items on construction, so one player's wording
        # cannot leak into the next player's modal.
        self.confirm.description = (
            f"Type {CANCELLATION} to withdraw {card_name}. The "
            f"{cost:,} {currency} you paid is not refunded."
        )

    def _read(self) -> bool:
        return confirmed(self.confirm.component.value, CANCELLATION)


type SubmitRequest = tuple[bool, bool]
"""Whether the word was typed, and whether to stop asking."""


class ConfirmSubmitModal(CallbackModal[SubmitRequest], title="Send A Card"):
    """
    Confirms sending one already-resolved copy to the grader.

    The whole of the confirm step when the copy came from the binder.
    `SubmitCopyModal` cannot name a price, because the price comes off
    a rarity the typed tag has not resolved yet, so the board answers
    it with a screen of its own; here the copy was resolved before the
    button was rendered and the figures fit on the field's label.

    The price is named before it is charged
    ---------------------------------------
    The label carries the cost and the wait, and the only way past it
    is typing the word. That is the same guarantee
    `GradingConfirmEmbed` gives on the board's confirm screen, on one
    field instead of one page — so no new screen, no new view state,
    and the binder is untouched behind the modal.

    The figures come from the config through the cog rather than
    through `GradingService.resolve`, because both are resolvable from
    the print's rarity and a render cannot await. They cannot disagree
    on the number; what the cog cannot answer is whether the
    submission is possible, which is why `submit` re-runs every check
    behind this.

    The tick reports alongside the word and writes nothing. Turning
    `CONFIRM_GRADING` off is the cog's to do, the same way the
    submission is.

    Parameters
    ----------
    on_submit : `ItemCallback[SubmitRequest]`
        Called with the interaction and what was submitted.
    card_name : `str`
        The card being sent, for the field's description.
    cost : `int`
        What the submission costs.
    currency : `str`
        What it is paid in, as a label.
    seconds : `int`
        How long it will take.
    """

    confirm = confirm_field(None, SUBMISSION)

    silence = ui.Label(
        text        = "Don't Ask Again",
        description = (
            "Tick to send straight away next time. Turn the "
            "confirmation back on in /settings."
        ),
        component   = ui.Checkbox(custom_id="grading_silence_input"),
    )

    def __init__(
        self,
        on_submit: ItemCallback[SubmitRequest],
        *,
        card_name: str,
        cost:      int,
        currency:  str,
        seconds:   int,
    ) -> None:
        super().__init__(on_submit)

        # Safe to write per instance: discord.py deepcopies a modal's
        # class-level items on construction, so one player's figures
        # cannot leak into the next player's modal.
        field      = self.confirm
        field.text = (
            f"Costs {cost:,} {currency} · ready in {duration(seconds)}"
        )[:LABEL_LIMIT]
        field.description = (
            f"Type {SUBMISSION} to send {card_name} to the grader."
        )

    def _read(self) -> SubmitRequest:
        return (
            confirmed(self.confirm.component.value, SUBMISSION),
            self.silence.component.value,
        )
