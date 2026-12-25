from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "CurrencyCode",
)


class CurrencyCode(ScrydexEnum):
    """The currency a price is quoted in, as an ISO 4217 code."""

    USD = "USD"
    JPY = "JPY"
