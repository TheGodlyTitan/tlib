from __future__ import annotations
from typing import Any

from pydantic import AliasChoices, BaseModel, Field


__all__ = (
    "Envelope",
)


class Envelope(BaseModel):
    """The wrapper around every answer.

    Attributes
    ----------
    total_count : `int` | `None`
        Records in the whole collection. `None` for a single record.
    """

    data:        Any
    # The API sends the first spelling and its documentation the second.
    total_count: int | None = Field(
        default          = None,
        validation_alias = AliasChoices("total_count", "totalCount"),
    )
