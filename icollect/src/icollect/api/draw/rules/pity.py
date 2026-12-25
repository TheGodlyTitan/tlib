from __future__ import annotations

from pydantic import (
    field_validator,
    model_validator,
    BaseModel,
    Field,
)

from lib.enums import CardRarity, coerce_enum


class PityConfig(BaseModel):
    """
    Pity system configuration — guarantees a better result after a
    streak of low-rarity draws.

    Attributes
    ----------
    enabled : `bool`
        Whether the pity system is active.
    pool_id : `str`
        The ID of the print pool to use for a pity draw.
    threshold : `int`
        Number of consecutive eligible draws before pity triggers.
        Must be at least 1.
    counters : `list[CardRarity]`
        Rarities that increment the pity counter when drawn. Any
        other rarity resets the counter to zero. Must be non-empty
        if `enabled` is True.
    """

    # ── Configuration ─────────────────────────────────────────────────────────

    enabled:    bool
    pool_id:    str          = Field(min_length=1)
    threshold:  int          = Field(ge=1)
    counters:   list[CardRarity] = Field(default_factory=list)

    # ── Validators ────────────────────────────────────────────────────────────

    @field_validator("counters", mode="before")
    @classmethod
    def validate_counters(cls, v: list[str | CardRarity]) -> list[CardRarity]:
        """
        Coerce rarity slugs into `CardRarity` members.

        Raises
        ------
        `ValueError`
            If an item matches no `CardRarity` slug.
        """
        return [coerce_enum(CardRarity, r) for r in v]

    @model_validator(mode="after")
    def _validate_counters_when_enabled(self) -> PityConfig:
        """
        Require at least one counting rarity whenever pity is enabled.

        Raises
        ------
        `ValueError`
            If `enabled` is set and `counters` is empty, which would
            leave the pity counter unable to increment.
        """
        if self.enabled and not self.counters:
            raise ValueError(
                "PityConfig.counters cannot be empty when enabled is True — "
                "the pity counter would never increment."
            )
        return self