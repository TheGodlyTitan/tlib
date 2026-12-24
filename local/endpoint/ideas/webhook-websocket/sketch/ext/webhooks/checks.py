from __future__ import annotations
from typing import TYPE_CHECKING
import hashlib
import hmac
import time

from endpoint.errors import ConfigurationError

from .errors import SignatureError

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence


__all__ = (
    "TOLERANCE",
    "check_digest",
    "check_keys",
    "check_age",
)


TOLERANCE = 300
"""Seconds a delivery's timestamp may be from this machine's clock."""


def check_keys(keys: Sequence[bytes]) -> None:
    """Raise unless there is a key and none is empty.

    Raises
    ------
    `ConfigurationError`
        If a key is missing or empty, since anyone can sign with that.
    """
    if not keys or not all(keys):
        raise ConfigurationError("a webhook signing secret is missing or empty")


def check_age(timestamp: str, tolerance: int) -> None:
    """Raise if a delivery was signed too long ago, or in the future.

    Raises
    ------
    `SignatureError`
        If it is outside `tolerance` seconds, or is not a whole number.
    """
    try:
        # Whole numbers throughout: a long one would overflow a float.
        age = abs(int(time.time()) - int(timestamp))
    except ValueError:
        raise SignatureError("the timestamp is not a number") from None
    if age > tolerance:
        raise SignatureError(f"the timestamp is over {tolerance}s away")


def check_digest(
    keys:   Iterable[bytes],
    signed: bytes,
    given:  Iterable[bytes],
) -> None:
    """Raise unless one key gives one of the digests a delivery carries.

    Both sides may hold several, as each does while a secret is rotated.

    Raises
    ------
    `SignatureError`
        If no pair matches.
    """
    expected = [hmac.new(key, signed, hashlib.sha256).digest() for key in keys]
    if not any(
        hmac.compare_digest(ours, theirs)
        for theirs in given for ours in expected
    ):
        raise SignatureError("the signature does not match")
