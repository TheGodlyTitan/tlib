from __future__ import annotations
from pydantic import (
    field_validator,
    BaseModel,
    Field,
)

from utils.pydantic import validate_snowflake


__all__ = (
    "AdminCogConfig",
)


class AdminCogConfig(BaseModel):
    """
    Admin extension configuration: who may open the panel, and how it
    draws itself.

    Deliberately not frozen. `enabled` is written at runtime by the
    extension controls panel, which is the one place in this codebase that
    mutates a loaded config — the alternative is reconstructing the model
    on every toggle, and the switch has to be the same object the cog
    reads or the toggle would not take effect until a restart.

    Attributes
    ----------
    enabled : `bool`
        Whether admin commands are currently available. Enforced by the
        shared `ExtensionGate`, the same as every other extension's
        switch.
    user_ids : `list[int]`
        Discord user IDs permitted to run admin commands.
    analytics_window : `int`
        How many of the most recent draw-log entries the windowed figures
        cover. Entries rather than hours, because a fixed time window says
        nothing useful across very different draw rates.
    result_ttl : `float`
        Seconds a panel's action result stays on screen before it deletes
        itself. The panel message is never swept; only the results sent
        alongside it are.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:  bool
    user_ids: list[int]

    analytics_window: int   = Field(default=1000, ge=1)
    result_ttl:       float = Field(default=15.0, gt=0)

    # ── Validators ────────────────────────────────────────────────────────────

    @field_validator("user_ids")
    @classmethod
    def validate_user_ids(cls, value: list[int]) -> list[int]:
        """
        Ensure every user id is a valid Discord snowflake.

        Parameters
        ----------
        value : `list[int]`
            The raw list of admin user ids.

        Returns
        -------
        `list[int]`
            The value, unchanged, once validated.

        Raises
        ------
        `ValueError`
            If any entry isn't a valid snowflake.
        """
        for user_id in value:
            validate_snowflake(user_id)
        return value
