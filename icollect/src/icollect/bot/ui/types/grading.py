from __future__ import annotations
from enum import (
    StrEnum,
    auto,
)


__all__ = (
    "GradingScreen",
)


class GradingScreen(StrEnum):
    """
    Which screen a grading view is currently on.

    An enum rather than a flag per screen. A boolean resolved the two
    screens 1.0.0 shipped; it cannot resolve four, and a flag each is
    a state space where two of them are true at once. The guide
    carries no payload either, so no payload-shaped field could have
    stood in for it.

    `GradingView._current_page` dispatches on this rather than on a
    chain of `is not None` tests, so the screens are mutually
    exclusive by construction and the branch order is not
    load-bearing. The history arrived the way the guide did: one
    member and one branch.

    Members
    -------
    HOME :
        The board of slots, which is where every session starts.
    CONFIRM :
        The quote for one copy, with its cost named before anything is
        paid.
    GUIDE :
        The grade scale and how the feature works, read off the enum
        and nothing else.
    HISTORY :
        The paged list of what the player has had graded. The only
        screen of the four that pages, which is why the view's page
        number resets on every transition out of it.
    """

    HOME    = auto()
    CONFIRM = auto()
    GUIDE   = auto()
    HISTORY = auto()
