from __future__ import annotations

from scrydex.models import TCGModel


__all__ = (
    "MTGModel",
)


class MTGModel(TCGModel):
    """Base for every Magic: The Gathering model in this SDK.

    A direct child of `TCGModel`, which is what makes it this game's
    base: it is what every shared model this game uses is scoped by,
    and what an `isinstance` check against one game's models tests.
    Carries no shared behaviour.
    """
    pass
