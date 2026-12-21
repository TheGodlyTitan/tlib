from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "MAX_SELECT_OPTIONS",
    "WishlistCogConfig",
)


# Discord's per-select option limit, which the wishlist page edits
# through. `icollect.bot.ui` holds the same number for the selects
# themselves, and this is deliberately not imported from there: a cog's
# package root must not reach a Discord-facing module, or its deferred
# `setup()` import stops being deferred — which
# `test_extension_root_imports` enforces, and this config is reached
# from that root.
#
# `ICollectConfig` reads it to bound `api.wishlist.max_entries`: the
# cap is a game rule, the ceiling is this client's, and a rule that
# spans two sections belongs on the model that holds both.
MAX_SELECT_OPTIONS = 25


class WishlistCogConfig(BaseModel):
    """
    Wishlist configuration for this client: the master switch.

    How many prints a player may want at once is a rule every client
    honours and the API reads it, so it lives on `APIConfig.wishlist`
    and is defined in `icollect.api.wishlist`.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False every entry point
        refuses, the context menu included.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
