from __future__ import annotations

from pydantic import BaseModel


class RestorationCogConfig(BaseModel):
    """
    Whether this client's `/restore` undoes a soft-delete.

    A soft-deleted account stays restorable until the retention sweep
    physically removes it. The window advertised by
    `AccountDeletedEmbed` is therefore the sweep's schedule rather than a
    check made here: an account a day past its retention window restores
    fine if the sweep has not yet run.

    Attributes
    ----------
    enabled : `bool`
        Whether players can currently restore a soft-deleted account.
        Forced to False if the parent `AccountsCogConfig.enabled` is
        False.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled: bool
