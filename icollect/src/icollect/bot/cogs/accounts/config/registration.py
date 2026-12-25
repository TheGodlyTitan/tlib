from __future__ import annotations

from pydantic import BaseModel


class RegistrationCogConfig(BaseModel):
    """
    Whether this client's `/start` opens a new account.

    The switch and nothing else. What the new account is granted is a
    rule the service layer reads — the same balances whichever client
    typed the command — and lives on `AccountsAPIConfig.registration`.

    Attributes
    ----------
    enabled : `bool`
        Whether new player registration is currently open. Forced to
        False if the parent `AccountsCogConfig.enabled` is False.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
