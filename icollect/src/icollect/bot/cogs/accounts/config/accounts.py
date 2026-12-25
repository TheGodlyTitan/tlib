from __future__ import annotations

from pydantic import (
    model_validator,
    BaseModel,
)

from .registration import RegistrationCogConfig
from .restoration import RestorationCogConfig
from .deletion import DeletionCogConfig


class AccountsCogConfig(BaseModel):
    """
    Accounts configuration for this client: four switches, no rules.

    `enabled` is the module-wide switch: when False it overrides and
    disables every sub-config below regardless of their own `enabled`
    value, so `registration.enabled` / `deletion.enabled` /
    `restoration.enabled` always reflect the true, effective state and
    callers never need to check the parent flag separately.

    Not here: what the actions do
    -----------------------------
    What a registration grants, whether a deletion purges outright, the
    status cache and the retention policy are all rules the service
    layer reads rather than switches over a command, and all four sit on
    `APIConfig.accounts`. That is also what keeps the sweep running
    while this switch is off, so turning registration off does not
    quietly stop honouring deletion requests already made.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the whole accounts extension.
    registration : `RegistrationCogConfig`
        Whether `/start` opens a new account.
    deletion : `DeletionCogConfig`
        Whether the delete button is offered.
    restoration : `RestorationCogConfig`
        Whether `/restore` is offered.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:      bool
    registration: RegistrationCogConfig
    deletion:     DeletionCogConfig
    restoration:  RestorationCogConfig

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def apply_master_switch(self) -> AccountsCogConfig:
        """
        Force every sub-config's enabled flag to False when the
        module-wide flag is False.

        Returns
        -------
        `AccountsCogConfig`
            This instance, with sub-config enabled flags corrected if
            needed.
        """
        if not self.enabled:
            self.registration.enabled = False
            self.deletion.enabled     = False
            self.restoration.enabled  = False
        return self
