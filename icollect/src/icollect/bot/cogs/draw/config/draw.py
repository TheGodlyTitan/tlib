from __future__ import annotations

from pydantic import (
    model_validator,
    BaseModel,
)

from api.draw.rules import ChallengeConfig

from .reveal import RevealConfig
from .broadcast import BroadcastConfig
from .colors import TierColorsConfig


class DrawCogConfig(BaseModel):
    """
    How a draw is shown in Discord, and whether it is offered at all.

    The half of the draw section a second client would not read. What
    a draw *gives* — the pool it rolls, the odds, the rewards, how
    often it may be asked for, and whether a cadence scores as
    scripted — is `DrawAPIConfig`, because another client drawing the
    same card has to agree about all of it. A card held face down
    until its owner turns it over, a channel told about a rare pull,
    and the prompt a flagged player answers are this client's own.

    The switch is here
    ------------------
    The admin panel's toggle is a Discord control over a Discord
    command, and `toggleable_extensions` finds it by walking the
    config namespaces for an `enabled` field, so it does not care
    which half carries it.

    Attributes
    ----------
    enabled : `bool`
        Whether the draw command is currently active.
    reveal : `RevealConfig`
        Mystery reveal (hide/reveal) feature configuration.
    broadcast : `BroadcastConfig`
        Rare-pull broadcast channel and threshold configuration.
    challenge : `ChallengeConfig`
        What a player the detector flagged is asked to do. Defined in
        `api.draw.rules` because `ChallengeRegistry` reads it and
        nothing under `api/` may import this layer.
    colors : `TierColorsConfig`
        The embed colour a drawn print takes, by print tier.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:   bool
    reveal:    RevealConfig
    broadcast: BroadcastConfig
    challenge: ChallengeConfig
    colors:    TierColorsConfig

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_thresholds(self) -> DrawCogConfig:
        """
        Require a broadcast to be at least as rare as a mystery reveal.

        Both are "how special was this pull" cutoffs and they are read
        from the same odds. A broadcast threshold looser than the reveal
        threshold would announce pulls to the whole server that the
        drawing player was not even shown a reveal for, which is not a
        configuration anyone means — and because both are expressed as
        "1 in N", getting them the wrong way round is an easy slip to
        make and an invisible one to live with.

        Only checked where both features are on; either one off makes the
        comparison meaningless rather than wrong.
        """
        if not (self.reveal.enabled and self.broadcast.enabled):
            return self

        if self.broadcast.threshold > self.reveal.threshold:
            raise ValueError(
                f"draw.broadcast.threshold (1 in "
                f"{self.broadcast.threshold_denominator}) is more common than "
                f"draw.reveal.threshold (1 in "
                f"{self.reveal.threshold_denominator}) — pulls would be "
                f"announced publicly without the player getting a reveal. "
                f"Broadcast should be the rarer of the two."
            )

        return self
