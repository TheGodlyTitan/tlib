"""``GET /account/v1/usage``, validated. docs/json/usage.json is the sample.

The one response the SDK reads for itself rather than for a caller, which
is why it lives here and not under ``models/``: nothing in the domain
stratum has any business with it, and the runtime must not import upward to
reach a base class.
"""

from __future__ import annotations

import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from ..errors import ModelValidationError

__all__ = ("DailyUsage", "UsageInfo")


class DailyUsage(BaseModel):
    """One row of ``daily_usage``. Days with zero consumption are included."""

    model_config = ConfigDict(frozen=True)

    date: datetime.date
    credits_consumed: int


class UsageInfo(BaseModel):
    """The account's own figures, authoritative about the past only.

    Extra fields are kept rather than rejected: this is an API response, and
    a field Scrydex adds must not stop the SDK reading the ones it needs.
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    total_credits_consumed: int
    overage_credits_consumed: int = 0
    credits_remaining: int
    period_start: datetime.datetime
    period_end: datetime.datetime
    daily_usage: list[DailyUsage] = []

    @property
    def allowance(self) -> int:
        """D-11: ``total_credits_consumed + credits_remaining`` is the plan
        allowance, and the allowance identifies the plan.

        Stated once, here, so no other module repeats the arithmetic. It is
        the *plan* allowance and not the spendable budget: measured
        2026-11-11, it does not account for the account credit cap.
        """
        return self.total_credits_consumed + self.credits_remaining

    @property
    def period_key(self) -> str:
        """The ledger key. Periods are anchored to the account, not to the
        calendar, so this comes from the endpoint and is never computed."""
        return self.period_start.isoformat()

    @classmethod
    def from_payload(cls, payload: Any) -> UsageInfo:
        """Unwrap the ``data`` envelope and validate what is inside.

        A body the model cannot parse raises ``ModelValidationError`` with
        the body attached, rather than a ``pydantic`` traceback: the SDK
        must not die with somebody else's exception over an account read.
        """
        data = payload
        if isinstance(payload, dict) and "data" in payload:
            data = payload["data"]
        try:
            return cls.model_validate(data)
        except ValidationError as exc:
            raise ModelValidationError(
                "GET /account/v1/usage returned a body this SDK cannot read",
                raw_data=payload,
                validation_error=exc,
                model=cls,
            ) from exc
