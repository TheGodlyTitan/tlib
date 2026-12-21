from __future__ import annotations

from pydantic import (
    model_validator,
    BaseModel,
    Field,
)


__all__ = (
    "EconomyConfig",
)


class EconomyConfig(BaseModel):
    """
    How often buffered transaction entries are written, and how many.

    `max_batch / flush_seconds` is the sustained ceiling in entries per
    second. There is no `enabled` field: the flush is the only drain of
    a buffer services keep filling, so it is not a feature to turn off.

    Attributes
    ----------
    flush_seconds : `float`
        Seconds between flushes. Above zero.
    max_batch : `int`
        The most entries one flush writes. A backlog above this is
        written by the following flushes.
    max_entries : `int`
        The most entries the buffer holds before dropping its oldest.
        At least `max_batch`.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    flush_seconds: float = Field(gt=0)
    max_batch:     int = Field(ge=1)
    max_entries:   int = Field(ge=1)

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def _check_bound(self) -> EconomyConfig:
        """
        Reject a buffer smaller than one batch.

        Raises
        ------
        `ValueError`
            If `max_entries` is below `max_batch`.
        """
        if self.max_entries < self.max_batch:
            raise ValueError(
                f"max_entries ({self.max_entries}) is below "
                f"max_batch ({self.max_batch})",
            )
        return self
