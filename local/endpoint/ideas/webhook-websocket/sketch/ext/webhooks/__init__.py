"""Proves a webhook delivery is genuine and decodes it.

It takes a body and its headers from whatever web framework received
them. It opens no port and runs no handler.
"""
from .errors import SignatureError
from .signature import Signature
from .standard import StandardSignature
from .timestamped import TimestampedSignature
from .webhook import Webhook


__all__ = (
    "TimestampedSignature",
    "StandardSignature",
    "SignatureError",
    "Signature",
    "Webhook",
)
