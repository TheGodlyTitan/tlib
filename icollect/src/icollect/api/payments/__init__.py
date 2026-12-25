"""
Payments
~~~~~~~~
One player paying another: what may be transferred, how much, who is
eligible, and how often.

Reads `icollect.database` and the accounts, economy and leveling
extensions for the gates a transfer has to pass. Imports no Discord
client code.
"""
from __future__ import annotations

from .errors   import *
from .config   import (
    PaymentsAPIConfig,
    CooldownsConfig,
)
from .types    import TransferResult
from .throttle import (
    PaymentThrottle,
    configure_throttle,
    payment_throttle,
)
from .service  import PaymentsService


__version__ = "3.0.0"
__all__ = (
    "PaymentsAPIConfig",
    "CooldownsConfig",
    "TransferResult",
    "PaymentThrottle",
    "configure_throttle",
    "payment_throttle",
    "PaymentsService",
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
