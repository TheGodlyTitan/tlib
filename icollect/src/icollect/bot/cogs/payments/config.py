from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "PaymentsCogConfig",
)


class PaymentsCogConfig(BaseModel):
    """
    Pay configuration for this client: the master switch.

    What may be transferred, how much, who is eligible and how often
    are rules every client honours, and the API reads all five, so
    they live on `APIConfig.payments` and are defined in
    `icollect.api.payments`.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/pay` refuses.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
