from __future__ import annotations

from pydantic import (
    model_validator,
    ConfigDict,
    BaseModel,
    Field,
)

from lib.enums import ContentScope


class RecencyWindow(BaseModel):
    """
    A single recency exclusion window.

    Attributes
    ----------
    enabled : `bool`
        Whether this recency window is active.
    window : `int`
        Number of recent draws to track and avoid repeating. Must be at
        least 1.
    scope : `ContentScope`
        Whether uniqueness is checked by card (any variant blocks all
        variants) or by print (only the exact print/variant is blocked).
    """

    enabled: bool
    window:  int = Field(ge=1)
    scope:   ContentScope


class RecencyConfig(BaseModel):
    """
    Recency window configuration — avoids repeating recently-drawn cards,
    checked at both the player and global level.

    Soft avoidance, not a guarantee: the roll is retried up to
    `max_attempts` times and then accepts a repeat.

    Attributes
    ----------
    player : `RecencyWindow`
        Avoids repeating a card this specific player recently drew.
    global_ : `RecencyWindow`
        Avoids repeating a card that was recently drawn by anyone.
    max_attempts : `int`
        Maximum reroll attempts before accepting a repeat. At least 1.
    """

    model_config = ConfigDict(populate_by_name=True)

    player:       RecencyWindow
    global_:      RecencyWindow = Field(alias="global")
    max_attempts: int           = Field(ge=1)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def enabled(self) -> bool:
        """Whether either window is active — i.e. whether to filter at all."""
        return self.player.enabled or self.global_.enabled

    @property
    def scopes(self) -> tuple[ContentScope, ...]:
        """The distinct scopes the active windows exclude on."""
        return tuple({
            window.scope
            for window in (self.player, self.global_)
            if window.enabled
        })

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_scopes(self) -> RecencyConfig:
        """
        Reject a scope the exclusion logic cannot honour.

        Only `PRINT` and `CARD` are expressible; they are what the draw
        log records per row.

        Raises
        ------
        `ValueError`
            If an enabled window excludes on any other scope.
        """
        allowed = (ContentScope.PRINT, ContentScope.CARD)

        for name, window in (("player", self.player), ("global", self.global_)):
            if window.enabled and window.scope not in allowed:
                raise ValueError(
                    f"recency.{name}.scope is {window.scope.value!r}, which "
                    f"the draw log cannot express — only "
                    f"{', '.join(scope.value for scope in allowed)} are recorded "
                    f"per draw."
                )

        return self
