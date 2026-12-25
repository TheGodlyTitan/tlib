from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "BinderCogConfig",
)


class BinderCogConfig(BaseModel):
    """
    Binder configuration for this client: the master switch.

    Why there is a config at all
    ----------------------------
    `toggleable_extensions` discovers the admin panel's switches from
    the sections on `DiscordConfig`, so an extension with no section
    cannot be turned off by an operator. The section exists for that
    switch.

    Nothing else is configurable on purpose. Page size comes from
    `ListPage.ROWS_PER_PAGE`, which Discord's select limit fixes at 25,
    and the view timeout matches the catalog's 180 seconds. Neither is
    a dial an operator would turn.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False every entry point
        refuses, the profile button included.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
