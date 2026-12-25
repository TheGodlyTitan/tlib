from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "GradingCogConfig",
)


class GradingCogConfig(BaseModel):
    """
    Grading configuration for this client: the master switch.

    The whole section, and deliberately so. Every other decision
    grading makes is a rule a second client would honour — what a
    submission costs, how long it takes, how many a player may have
    out, and how likely each grade is — so all of it sits on
    `APIConfig.grading` and is defined in `icollect.api.grading`.

    What is not a dial here, and why
    --------------------------------
    The board's row count is `api.grading.slots`, bounded by Discord's
    select limit, and the view's 180-second timeout matches every other
    browsing session in the bot. Neither is a figure an operator would
    turn independently of the rule behind it.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/grading`
        refuses.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
