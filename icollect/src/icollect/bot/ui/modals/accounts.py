from __future__ import annotations
from typing import TYPE_CHECKING

from .generics import CallbackModal
from .helpers import (
    CONFIRMATION,
    confirm_field,
    confirmed,
)

if TYPE_CHECKING:
    from ..types import ItemCallback


__all__ = (
    "DeleteAccountModal",
)


class DeleteAccountModal(CallbackModal[bool], title="Delete Account"):
    """
    Deletes the player's own account, once they type the word.

    The confirmation that `/delete` got by being run twice. A button on
    the settings menu cannot ask for that, and two presses of one
    dangerous button is the gesture `admin.DeleteModal` already moved
    away from: a typed word states the consequence on one screen and
    cannot be produced by pressing the same thing twice.

    A purge is the deletion a player can never walk back, so the field
    says which of the two they are about to do rather than leaving it
    to the embed that arrives afterwards.
    """

    confirm = confirm_field()

    def __init__(
        self,
        on_submit: ItemCallback[bool],
        *,
        permanent: bool,
    ) -> None:
        super().__init__(on_submit)

        # Safe to write per instance: discord.py deepcopies a modal's
        # class-level items on construction, so one player's wording
        # cannot leak into the next player's modal.
        self.confirm.description = (
            f"Type {CONFIRMATION}. Your account cannot be restored."
            if permanent else
            f"Type {CONFIRMATION} to delete your account."
        )

    def _read(self) -> bool:
        return confirmed(self.confirm.component.value)
