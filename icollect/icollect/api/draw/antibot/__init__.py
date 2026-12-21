"""
Anti-Automation
~~~~~~~~~~~~~~~
Detects scripted draw cadence and challenges it.

`BotDetector` scores how automated a player's timing looks and decides
whether to act; `ChallengeRegistry` owns the prompt it acts with. Neither
knows about Discord: the view in `draw.view` renders a challenge and
reports the answer back.
"""
from .detector import (
    Suspicion,
    DrawTiming,
    BotDetector,
)
from .challenge import (
    CHALLENGE_ICONS,
    Challenge,
    ChallengeRegistry,
)


__all__ = (
    "Suspicion",
    "DrawTiming",
    "BotDetector",
    "CHALLENGE_ICONS",
    "Challenge",
    "ChallengeRegistry",
)
