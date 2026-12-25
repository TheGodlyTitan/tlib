from __future__ import annotations
from typing import Literal
from pathlib import Path

from pydantic import (
    field_validator,
    BaseModel,
)
from utils.pydantic import validate_snowflake


class IconsConfig(BaseModel):
    """
    Icon registry configuration.

    Attributes
    ----------
    path : `Path`
        Directory containing icon/emoji definition YAML files.
    fallback_id : `int`
        Snowflake ID of the emoji used when a lookup yields no result.
    on_missing : `Literal["raise", "warn"]`
        What an exhaustive enum domain does when one of its members has
        no icon at all (no key in its YAML section — an explicit `null`
        is a deliberate placeholder, not a miss). `"raise"` fails the
        load; `"warn"` logs and serves the fallback for that member.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    path:        Path
    fallback_id: int
    on_missing:  Literal["raise", "warn"] = "warn"

    # ── Validation ────────────────────────────────────────────────────────────
    
    @field_validator("fallback_id")
    @classmethod
    def validate_fallback_id(cls, value: int) -> list[int]:
        """
        Ensure the `fallback_id` is a valid Discord snowflake.

        Parameters
        ----------
        value : `int`
            The expected emoji ID

        Returns
        -------
        `int`
            The value, unchanged, once validated.

        Raises
        ------
        ValueError
            If the value isn't a valid snowflake.
        """
        return validate_snowflake(value)