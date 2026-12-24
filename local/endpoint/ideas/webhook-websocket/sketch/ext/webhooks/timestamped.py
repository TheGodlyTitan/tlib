from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import Headers

from .errors import SignatureError
from .checks import (
    check_digest,
    check_keys,
    check_age,
    TOLERANCE,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "TimestampedSignature",
)


class TimestampedSignature:
    """One header reading ``t=<seconds>,v1=<hex>``, as Stripe sends.

    Parameters
    ----------
    header
        The header's name, in any case.
    secrets
        Used whole, any prefix included. Several are accepted, so a secret
        can be replaced without refusing deliveries.
    tolerance
        Seconds a delivery's timestamp may be from this machine's clock.
    """

    def __init__(
        self, header: str, *secrets: str, tolerance: int = TOLERANCE,
    ) -> None:
        self.header    = header
        self.keys      = [secret.encode() for secret in secrets]
        self.tolerance = tolerance
        check_keys(self.keys)

    def verify(self, body: bytes, headers: Mapping[str, str]) -> None:
        """Return if the delivery is genuine, or raise `SignatureError`."""
        value = Headers(headers).get(self.header)
        if not value:
            raise SignatureError(f"the {self.header} header is missing")

        pairs     = [part.strip().partition("=") for part in value.split(",")]
        timestamp = next((text for name, _, text in pairs if name == "t"), "")
        check_age(timestamp, self.tolerance)

        given = []
        for name, _, text in pairs:
            if name == "v1":
                try:
                    given.append(bytes.fromhex(text))
                except ValueError:
                    continue
        check_digest(self.keys, timestamp.encode() + b"." + body, given)
