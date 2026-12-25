from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Sequence

from pydantic import BaseModel, field_validator


__all__ = (
    "UIConfig",
    "TimezoneOption",
)


class TimezoneOption(BaseModel):
    """
    One timezone suggestion in the select menu.

    Attributes
    ----------
    label : `str`
        Human-readable label for Discord.
    value : `str`
        The IANA key for the timezone.
    """

    model_config = {"extra": "forbid"}

    label: str
    value: str

    @field_validator("value")
    @classmethod
    def _validate_value(cls, v: str) -> str:
        """Ensure the value is a valid IANA timezone key."""
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"Invalid IANA timezone key: {v}")
        return v


class UIConfig(BaseModel):
    """
    Configuration for bot UI components.

    Attributes
    ----------
    timezones : `Sequence[TimezoneOption]`
        The 25 timezone suggestions for the settings modal.
    """

    model_config = {"extra": "forbid"}

    timezones: Sequence[TimezoneOption] = []

    @field_validator("timezones")
    @classmethod
    def _validate_length(cls, v: Sequence[TimezoneOption]) -> Sequence[TimezoneOption]:
        """Ensure the timezones list does not exceed Discord's select limit."""
        if len(v) > 25:
            raise ValueError(
                f"{len(v)} timezone options exceed Discord's 25-option limit"
            )
        return v

    def get_label(self, key: str) -> str | None:
        """
        Get the label for a timezone key, if one exists in the list.

        Parameters
        ----------
        key : `str`
            The IANA timezone key.

        Returns
        -------
        `str` | `None`
            The matching label, or None if not found.
        """
        for option in self.timezones:
            if option.value == key:
                return option.label
        return None