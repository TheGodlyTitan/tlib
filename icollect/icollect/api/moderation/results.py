from __future__ import annotations
from dataclasses import dataclass


__all__ = (
    "ActionResult",
)


@dataclass(frozen=True, slots=True)
class ActionResult:
    """
    What one moderation action did.

    Attributes
    ----------
    ok : `bool`
        Whether the action took effect. `False` also covers correctly
        doing nothing, such as unbanning an ID that was never banned.
    summary : `str`
        One line naming what happened, shown to the admin verbatim.
    detail : `str` | `None`
        Extra context shown under the summary, if any.
    """

    ok:      bool
    summary: str
    detail:  str | None = None
