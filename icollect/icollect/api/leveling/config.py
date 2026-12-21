from __future__ import annotations

from pydantic import (
    field_validator,
    BaseModel,
)

from lib.enums import Unlock


__all__ = (
    "LevelingAPIConfig",
)


class LevelingAPIConfig(BaseModel):
    """
    The progression rules the API reads: the unlock curve.

    Attributes
    ----------
    unlocks : `dict[Unlock, int | None]`
        The level each unlock arrives at, or `None` for a feature that
        cannot be reached yet. Every member of `Unlock` must appear,
        and every level named must be at least 1.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    unlocks: dict[Unlock, int | None]

    # ── Validation ────────────────────────────────────────────────────────────

    @field_validator("unlocks")
    @classmethod
    def validate_unlocks(
        cls,
        value: dict[Unlock, int | None],
    ) -> dict[Unlock, int | None]:
        """
        Ensure every member of `Unlock` appears, with a level of at
        least 1 or `None`.

        Raises
        ------
        `ValueError`
            If an unlock is missing, or a level is below 1.
        """
        missing = set(Unlock) - set(value)
        if missing:
            names = ", ".join(sorted(unlock.value for unlock in missing))
            raise ValueError(f"every unlock needs a level, missing: {names}")

        invalid = sorted(
            unlock.value
            for unlock, level in value.items()
            if level is not None and level < 1
        )
        if invalid:
            names = ", ".join(invalid)
            raise ValueError(f"unlock levels start at 1, below it: {names}")

        return value
