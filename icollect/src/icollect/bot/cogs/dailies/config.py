from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "DailiesCogConfig",
)


class DailiesCogConfig(BaseModel):
    """
    Dailies configuration for this client: the master switch.

    The whole section, and deliberately so. What a claim pays, when
    the day turns over, what a streak is worth and what a milestone
    costs to reach are all rules a second client would honour, so all
    of them sit on `APIConfig.dailies` and are defined in
    `icollect.api.dailies`.

    What is not a dial here, and why
    --------------------------------
    The calendar's week start and its glyphs are fixed in the embed,
    and the view's 180-second timeout matches every other browsing
    session in the bot. A config section for a drawing is the kind of
    dial `CLAUDE.md` refuses.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/daily` refuses.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
