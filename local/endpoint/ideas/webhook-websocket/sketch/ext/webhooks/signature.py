from __future__ import annotations
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "Signature",
)


class Signature(Protocol):
    """Checks one API's way of signing a delivery."""

    def verify(self, body: bytes, headers: Mapping[str, str]) -> None:
        """Return if the delivery is genuine.

        Parameters
        ----------
        body
            The body as it arrived, before any parsing.
        headers
            The delivery's headers, their names in any case.

        Raises
        ------
        `SignatureError`
            If the signature is missing, malformed, too old or wrong.
        """
        ...
