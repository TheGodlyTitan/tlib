from __future__ import annotations

from pydantic import (
    model_validator,
    BaseModel,
    Field,
)


class HeuristicsConfig(BaseModel):
    """
    What the detector measures, and how much each signal counts.

    Three signals, each scored 0.0–1.0 and combined by weight. None is
    thresholded on its own.

    Attributes
    ----------
    sample_size : `int`
        How many recent draw intervals to keep per player. The window the
        signals are measured over.
    min_samples : `int`
        Intervals required before any score is produced. Below this the
        detector reports zero suspicion.
    regularity_weight : `float`
        Weight of the interval-regularity signal, scored as the
        coefficient of variation of the recent intervals and so
        scale-free.
    promptness_weight : `float`
        Weight of the promptness signal — how tightly draws hug the
        cooldown floor.
    volume_weight : `float`
        Weight of the volume signal — sustained draw rate against
        `volume_per_hour`.
    volume_per_hour : `int`
        Draws per hour that scores the volume signal at 1.0. Rates below
        it score proportionally.
    promptness_grace : `float`
        Seconds above the cooldown floor still counted as instant.
    """

    sample_size: int = Field(ge=2)
    min_samples: int = Field(ge=2)

    regularity_weight: float = Field(ge=0.0)
    promptness_weight: float = Field(ge=0.0)
    volume_weight:     float = Field(ge=0.0)

    volume_per_hour:  int   = Field(gt=0)
    promptness_grace: float = Field(ge=0.0)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def total_weight(self) -> float:
        """Sum of every signal weight, used to normalise the score."""
        return (
            self.regularity_weight
            + self.promptness_weight
            + self.volume_weight
        )

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_weights(self) -> HeuristicsConfig:
        """
        Require one weighted signal, and samples enough to fill the window.

        Raises
        ------
        `ValueError`
            If every weight is zero, which would report detection active
            while scoring every player at zero, or if `min_samples`
            exceeds `sample_size`, which never scores at all.
        """
        if self.total_weight <= 0:
            raise ValueError(
                "antibot.heuristics has every weight at zero — detection "
                "would never fire. Disable antibot instead, or give at "
                "least one signal weight."
            )

        if self.min_samples > self.sample_size:
            raise ValueError(
                f"antibot.heuristics.min_samples ({self.min_samples}) exceeds "
                f"sample_size ({self.sample_size}) — the detector would never "
                f"hold enough intervals to score."
            )

        return self


class ChallengeConfig(BaseModel):
    """
    The challenge shown once a player's score crosses the threshold.

    Authored in `config/discord/draw.yml` and composed by `DrawCogConfig`,
    but defined here because `ChallengeRegistry` reads it.

    Attributes
    ----------
    options : `int`
        How many icons to offer. Two to five, Discord's buttons per row.
    attempts : `int`
        Wrong answers allowed before the challenge fails.
    timeout : `float`
        Seconds before an unanswered challenge expires.
    """

    options:  int   = Field(ge=2, le=5)
    attempts: int   = Field(ge=1)
    timeout:  float = Field(gt=0)


class AntiBotConfig(BaseModel):
    """
    Anti-automation configuration.

    The detector half: whether a player looks automated, from draw timing
    alone, and nothing else about them. What is done about it is
    `ChallengeConfig`.

    Attributes
    ----------
    enabled : `bool`
        Whether draws are scored for automation at all. False skips both
        halves and records nothing.
    threshold : `float`
        Suspicion score, 0.0–1.0, at or above which a challenge is
        issued.
    dry_run : `bool`
        Score and log, but never challenge.
    grace_draws : `int`
        Draws allowed after a player passes a challenge before they can
        be challenged again.
    heuristics : `HeuristicsConfig`
        What the detector measures.
    """

    enabled:     bool
    threshold:   float = Field(gt=0.0, le=1.0)
    dry_run:     bool
    grace_draws: int   = Field(ge=0)

    heuristics: HeuristicsConfig

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        """
        Whether a challenge can actually be issued.

        False when disabled outright or in dry run; scoring still happens
        in dry run.
        """
        return self.enabled and not self.dry_run
