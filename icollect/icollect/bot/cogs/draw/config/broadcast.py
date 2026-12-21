from __future__ import annotations
from pydantic import (
    field_validator,
    BaseModel,
    Field
)

from utils.pydantic import validate_snowflake


class BroadcastConfig(BaseModel):
    """
    Broadcast configuration — announces very rare draws to a
    dedicated channel.

    Attributes
    ----------
    enabled : `bool`
        Whether broadcasting is active at all.
    channel_id : `int`
        The Discord channel ID to post broadcasts to.
    threshold_denominator : `int`
        The "1 in N" cutoff for what counts as broadcast-worthy,
        expressed as N for readability in YAML. Use `threshold`
        for the converted probability.
    """
    enabled:                bool
    channel_id:             int
    threshold_denominator:  int  = Field(alias="threshold", gt=1)

    # ── Properties ────────────────────────────────────────────────────────────
    
    @property
    def threshold(self) -> float:
        """The broadcast cutoff as a probability (1 / threshold_denominator)."""
        return 1 / self.threshold_denominator
    
    # ── Validators ────────────────────────────────────────────────────────────
    
    @field_validator("channel_id", mode="before")
    @classmethod
    def _validate_channel_id(cls, value: object) -> int:
        return validate_snowflake(value)