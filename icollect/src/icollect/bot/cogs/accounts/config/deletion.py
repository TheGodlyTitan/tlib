from __future__ import annotations

from pydantic import BaseModel


class DeletionCogConfig(BaseModel):
    """
    Whether this client offers a player the delete button.

    The switch and nothing else. What a deletion then does — soft-delete
    into the retention window, or purge outright — is a rule the service
    layer reads, and lives on `AccountsAPIConfig.deletion`.

    Attributes
    ----------
    enabled : `bool`
        Whether players can currently delete their own accounts, from
        the settings menu's Delete Account button. Forced to False if
        the parent `AccountsCogConfig.enabled` is False.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
