from __future__ import annotations

from pydantic import (
    BaseModel,
    Field,
)


__all__ = (
    "WishlistAPIConfig",
)


class WishlistAPIConfig(BaseModel):
    """
    The wishlist rules the API reads: how many prints a player may
    want at once.

    The upper bound on `max_entries` is an `ICollectConfig` validator
    rather than a field bound, since it comes from the client.

    Attributes
    ----------
    max_entries : `int`
        Base number of prints a player may wish for. At least one.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    max_entries: int = Field(ge=1)
