from __future__ import annotations
from typing import TYPE_CHECKING
import base64
import binascii

from endpoint.errors import ConfigurationError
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
    "StandardSignature",
)


class StandardSignature:
    """The symmetric scheme of the Standard Webhooks specification.

    Parameters
    ----------
    secrets
        Base64 text, with or without ``whsec_``. Several are accepted, so a
        secret can be replaced without refusing deliveries.
    tolerance
        Seconds a delivery's timestamp may be from this machine's clock.
    """

    def __init__(self, *secrets: str, tolerance: int = TOLERANCE) -> None:
        try:
            self.keys = [
                base64.b64decode(secret.removeprefix("whsec_"), validate=True)
                for secret in secrets
            ]
        except binascii.Error:
            raise ConfigurationError(
                "a Standard Webhooks secret is not base64",
            ) from None
        check_keys(self.keys)
        self.tolerance = tolerance

    def verify(self, body: bytes, headers: Mapping[str, str]) -> None:
        """Return if the delivery is genuine, or raise `SignatureError`."""
        found     = Headers(headers)
        delivery  = found.get("webhook-id")
        timestamp = found.get("webhook-timestamp")
        signature = found.get("webhook-signature")
        if not delivery or not timestamp or not signature:
            raise SignatureError("a webhook-* header is missing")
        check_age(timestamp, self.tolerance)

        given = []
        for each in signature.split():
            version, _, text = each.partition(",")
            if version == "v1":
                try:
                    given.append(base64.b64decode(text, validate=True))
                except ValueError:
                    continue
        signed = f"{delivery}.{timestamp}.".encode() + body
        check_digest(self.keys, signed, given)
