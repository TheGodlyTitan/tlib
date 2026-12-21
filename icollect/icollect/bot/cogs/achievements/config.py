from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "AchievementsCogConfig",
)


class AchievementsCogConfig(BaseModel):
    """
    Achievements configuration for this client: the master switch.

    The achievements themselves are not here. What each one is, what
    earns it and what it pays are rules a second client would have to
    agree about, so they live on `APIConfig.achievements` and are
    defined in `icollect.api.achievements`.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/achievements`
        refuses, no option appears on a profile, and no action earns
        or pays anything.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
