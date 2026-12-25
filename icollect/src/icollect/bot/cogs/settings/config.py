from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "SettingsCogConfig",
)


class SettingsCogConfig(BaseModel):
    """
    Settings configuration for this client: the master switch.

    Which preferences a player may change, and the page each appears
    on, are rules the API reads — `SettingsService` is handed the
    visible set — so they live on `APIConfig.settings` and are
    defined in `icollect.api.settings`.

    It does not switch the preferences off. The rows live in
    `player_settings` and the extensions that act on them read
    `SettingRepository` directly, so a disabled menu stops a player
    changing a setting and never stops one applying.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/settings`
        refuses and no settings button appears on a profile.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
