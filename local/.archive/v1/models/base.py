"""The one model base. docs/reference/models.md is its specification."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ("ScrydexModel",)


class ScrydexModel(BaseModel):
    """Shared Pydantic configuration, and a single ``isinstance`` check.

    ``extra="ignore"`` is models.md read literally: an unknown field must
    not break a caller, and it does not need keeping here either, because
    the cache holds the raw response for anyone who wants it.

    No ``get_json()`` and no ``to_dict()``. Pydantic's ``model_dump`` and
    ``model_dump_json`` are inherited and not wrapped.
    """

    model_config = ConfigDict(
        extra="ignore",
        populate_by_name=True,
    )
