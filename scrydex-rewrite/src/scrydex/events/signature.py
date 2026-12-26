from __future__ import annotations
from typing import TYPE_CHECKING
import hashlib
import hmac

from scrydex.errors import WebhookSignatureError
from scrydex.utils import utcnow

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "SIGNATURE_HEADER",
    "verify_signature",
)


SIGNATURE_HEADER = "x-scrydex-signature"
"""The header a delivery is signed in, in lower case."""

TOLERANCE_SECONDS = 300
"""How far from now a delivery may be signed. A copied one stops working after
that."""


# GAP-09: Endpoint has no check of signed deliveries.
def verify_signature(
    secret: bytes, body: bytes, headers: Mapping[str, str],
) -> None:
    """Raise unless a delivery was signed with `secret`, and recently.

    The header reads ``t=<seconds>,v1=<digest>``. It may carry more than one
    digest, and any of them may match.

    Parameters
    ----------
    body : `bytes`
        The body exactly as it arrived.

    Raises
    ------
    `WebhookSignatureError`
        If the delivery cannot be proved genuine.
    """
    header = next(
        (
            value for name, value in headers.items()
            if name.lower() == SIGNATURE_HEADER
        ),
        "",
    )
    if not header:
        raise WebhookSignatureError(f"no {SIGNATURE_HEADER} header")

    parts      = [part.strip().partition("=") for part in header.split(",")]
    timestamps = [value for name, _, value in parts if name == "t"]
    digests    = [value for name, _, value in parts if name == "v1" and value]
    if len(timestamps) != 1 or not digests:
        raise WebhookSignatureError("header is not t=...,v1=...")

    timestamp = timestamps[0]
    try:
        age = abs(utcnow().timestamp() - float(timestamp))
    except ValueError:
        raise WebhookSignatureError("timestamp is not a number") from None
    # Written this way round to refuse `nan`, which is neither.
    if not age <= TOLERANCE_SECONDS:
        raise WebhookSignatureError(
            f"timestamp is {age:.6g}s away, over the "
            f"{TOLERANCE_SECONDS}s tolerance",
        )

    signed   = timestamp.encode() + b"." + body
    expected = hmac.new(secret, signed, hashlib.sha256).hexdigest().encode()
    # As bytes, since `compare_digest` raises for text that is not ASCII.
    if not any(
        hmac.compare_digest(expected, digest.encode("utf-8", "replace"))
        for digest in digests
    ):
        raise WebhookSignatureError("digest does not match")
