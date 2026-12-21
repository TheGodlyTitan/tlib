from __future__ import annotations

from pydantic import (
    BaseModel,
    Field,
)

from .rules import (
    RecencyConfig,
    DiscardConfig,
    RewardsConfig,
    AntiBotConfig,
    PityConfig,
)


__all__ = (
    "CooldownConfig",
    "BufferConfig",
    "DrawAPIConfig",
)


class CooldownConfig(BaseModel):
    """
    How often a draw may be asked for.

    The detector's promptness signal measures against this window.

    Attributes
    ----------
    rate : `int`
        Number of draws permitted per window. At least 1.
    per_seconds : `float`
        Length of the window, in seconds. Above zero.
    owner_bypass : `bool`
        Whether bot owners bypass the limit entirely.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    rate:         int   = Field(ge=1)
    per_seconds:  float = Field(gt=0)
    owner_bypass: bool


class BufferConfig(BaseModel):
    """
    How often buffered draw entries are written to the log.

    Deliberately has no `enabled` field: the flush is the buffer's only
    drain, not a feature to switch off.

    Attributes
    ----------
    flush_seconds : `float`
        Seconds between flushes. Above zero. Also what a crash costs —
        copies drawn in the last window exist, their `draw_history` rows
        do not.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    flush_seconds: float = Field(gt=0)


class DrawAPIConfig(BaseModel):
    """
    The draw rules the API reads: what a draw rolls against, what it
    pays, how often it may be asked for, and how long its log row
    waits.

    How a draw is shown, and whether the extension answers at all, stays
    on `DrawCogConfig`.

    Attributes
    ----------
    pool_id : `str`
        The ID of the print pool used for draws.
    cooldown : `CooldownConfig`
        How often a draw may be asked for.
    rewards : `RewardsConfig`
        Reward types and settings granted on draw.
    discard : `DiscardConfig`
        Coins paid for throwing a drawn card away, by rarity.
    pity : `PityConfig`
        Pity draw configuration.
    recency : `RecencyConfig`
        Recency-window configuration affecting which prints a roll
        will accept.
    antibot : `AntiBotConfig`
        What scores a draw cadence as scripted. The detector half only;
        the challenge it raises lives on `DrawCogConfig`.
    buffer : `BufferConfig`
        How often buffered draw log entries are written.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    pool_id: str = Field(min_length=1)

    cooldown: CooldownConfig
    rewards:  RewardsConfig
    discard:  DiscardConfig
    pity:     PityConfig
    recency:  RecencyConfig
    antibot:  AntiBotConfig
    buffer:   BufferConfig

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def pool_ids(self) -> tuple[str, ...]:
        """
        Every pool id this config can roll against.

        The standard pool, plus the pity pool when pity is enabled.
        """
        if self.pity.enabled:
            return (self.pool_id, self.pity.pool_id)
        return (self.pool_id,)
