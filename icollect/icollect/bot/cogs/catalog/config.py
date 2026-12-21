from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "CatalogCogConfig",
)


class CatalogCogConfig(BaseModel):
    """
    Catalog configuration for this client: the master switch.

    Why there is a config at all
    ----------------------------
    `toggleable_extensions` discovers the admin panel's switches from
    the sections on `DiscordConfig`, so an extension with no section
    cannot be turned off by an operator. The catalog went without one
    and was therefore the only player-facing browser an operator could
    not close. The section exists for that switch, the way the
    binder's does.

    Nothing else is configurable on purpose. Page size is fixed by
    Discord's limit of 25 options in a select, the view's timeout
    matches every other browsing session in the bot, and the per
    command cooldowns are set on the commands. None is a dial an
    operator would turn.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False every `/catalog`
        command refuses, and the wishlist opens its print picker
        instead of handing a card to the catalog.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
