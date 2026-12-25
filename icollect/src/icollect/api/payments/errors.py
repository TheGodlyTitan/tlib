from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from api.accounts import AccountStatus
    from lib.enums import Currency


__all__ = (
    "PaymentError",
    "SelfPaymentError",
    "CurrencyNotTransferableError",
    "AmountNotANumberError",
    "AmountOutOfRangeError",
    "PaymentThrottledError",
    "RecipientUnavailableError",
    "RecipientDeclinesPaymentsError",
    "SenderLevelTooLowError",
    "InsufficientFundsError",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class PaymentError(Exception):
    """
    Base exception for every refused transfer.

    Every subclass is raised before or instead of a balance write, so
    catching one means nothing moved. Each carries the figures behind
    the refusal rather than player-facing wording.
    """


# ── Refusals ──────────────────────────────────────────────────────────────────

class SelfPaymentError(PaymentError):
    """A player aimed a transfer at themselves."""

    def __init__(self) -> None:
        super().__init__("A player cannot pay themselves.")


class CurrencyNotTransferableError(PaymentError):
    """
    The currency named is not on the transferable list.

    Attributes
    ----------
    currency : `Currency`
        The currency the player tried to send.
    allowed : `tuple[Currency, ...]`
        The currencies they may send instead, in config order.
    """

    def __init__(
        self,
        currency: Currency,
        allowed:  Sequence[Currency],
    ) -> None:
        self.currency = currency
        self.allowed  = tuple(allowed)

        super().__init__(
            f"{currency.value} cannot be transferred between players.",
        )


class AmountNotANumberError(PaymentError):
    """
    The amount the player typed is not a whole number.

    Attributes
    ----------
    typed : `str`
        What the player entered, with backticks removed and truncated
        to `MAX_QUOTED` characters. The refusal quotes it in a code
        span, which a backtick of their own would close early.
    """

    MAX_QUOTED: ClassVar[int] = 40
    """Characters of `typed` kept for quoting."""

    def __init__(self, typed: str) -> None:
        self.typed = typed.replace("`", "")[:self.MAX_QUOTED]

        super().__init__(f"{self.typed!r} is not a whole number.")


class AmountOutOfRangeError(PaymentError):
    """
    The amount falls outside the configured bounds on one transfer.

    Attributes
    ----------
    amount : `int`
        The amount the player asked to send.
    minimum : `int`
        The smallest transfer allowed.
    maximum : `int`
        The largest transfer allowed.
    """

    def __init__(
        self,
        amount:  int,
        minimum: int,
        maximum: int,
    ) -> None:
        self.amount  = amount
        self.minimum = minimum
        self.maximum = maximum

        super().__init__(
            f"{amount} is outside the transfer range "
            f"{minimum} to {maximum}.",
        )

    @property
    def is_under(self) -> bool:
        """Whether the amount fell below the minimum rather than above."""
        return self.amount < self.minimum


class PaymentThrottledError(PaymentError):
    """
    The sender has not cleared one of the spam windows yet.

    Attributes
    ----------
    retry_after : `float`
        Seconds left on the window.
    per_player : `bool`
        Whether the window hit was the one for this recipient rather
        than the sender's global one.
    """

    def __init__(
        self,
        retry_after: float,
        per_player:  bool,
    ) -> None:
        self.retry_after = retry_after
        self.per_player  = per_player

        scope = "this player" if per_player else "any player"
        super().__init__(
            f"Cannot pay {scope} for another "
            f"{retry_after:.0f}s.",
        )


class RecipientUnavailableError(PaymentError):
    """
    The recipient cannot receive currency.

    Distinct from the account errors, which are worded about the
    invoker; this one names the other player.

    Attributes
    ----------
    recipient_id : `int`
        The Discord ID that cannot receive.
    status : `AccountStatus`
        Their account status, never ACTIVE.
    """

    def __init__(
        self,
        recipient_id: int,
        status:       AccountStatus,
    ) -> None:
        self.recipient_id = recipient_id
        self.status       = status

        super().__init__(
            f"Recipient (ID: {recipient_id}) is {status.value}, "
            "not active.",
        )


class RecipientDeclinesPaymentsError(PaymentError):
    """
    The recipient has turned payments off.

    Their choice rather than their account, which is why it is its own
    refusal: `RecipientUnavailableError` says nothing a sender may
    learn about somebody else's status, and this says the one thing
    they may. A sender told only that the transfer failed would try
    again.

    Attributes
    ----------
    recipient_id : `int`
        The Discord ID that declined.
    """

    def __init__(self, recipient_id: int) -> None:
        self.recipient_id = recipient_id

        super().__init__(
            f"Recipient (ID: {recipient_id}) is not accepting "
            "payments.",
        )


class SenderLevelTooLowError(PaymentError):
    """
    The sender has not reached the level payments open at.

    Attributes
    ----------
    level : `int`
        The level the sender is on.
    required : `int`
        The level payments open at.
    """

    def __init__(
        self,
        level:    int,
        required: int,
    ) -> None:
        self.level    = level
        self.required = required

        super().__init__(
            f"Sender is level {level}, below the {required} "
            "a payment needs.",
        )


class InsufficientFundsError(PaymentError):
    """
    The sender cannot cover the transfer.

    Attributes
    ----------
    currency : `Currency`
        The currency they tried to send.
    amount : `int`
        The amount they tried to send.
    held : `int`
        What they hold, read back after the debit declined, so it may
        differ from what the debit compared against.
    """

    def __init__(
        self,
        currency: Currency,
        amount:   int,
        held:     int,
    ) -> None:
        self.currency = currency
        self.amount   = amount
        self.held     = held

        super().__init__(
            f"Cannot send {amount} {currency.value} — holding {held}.",
        )

    @property
    def shortfall(self) -> int:
        """How much more of the currency the transfer needed."""
        return self.amount - self.held
