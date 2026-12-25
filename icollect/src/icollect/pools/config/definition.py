from __future__ import annotations
from pydantic import (
    model_validator,
    BaseModel,
    Field,
)

from ..errors import (
    PoolFilterOverlapError,
    EmptyPoolFilterError,
)

from .filter import PoolFilter


__all__ = (
    "PoolDefinition",
)


class PoolDefinition(BaseModel):
    """
    One configured pool: an id plus optional include/exclude filters.

    No `include` = start with every print in the catalog. `include`
    present = start with nothing, only matches get in. `exclude` is
    always active (defaults to empty, matching nothing) and subtracts
    from whatever `include` produced.

    Attributes
    ----------
    id : `str`
        Unique identifier, referenced by `bot.draw` config and by
        `PoolManager.get_pool`.
    debug : `bool`
        Whether the walker logs an accept/reject line per print for this
        pool. Off by default — on a full catalog it is one line per
        print.
    include : `PoolFilter` | `None`
        What gets in. None starts from the whole catalog.
    exclude : `PoolFilter`
        What comes back out. Empty by default, which removes nothing.
    """

    id:      str
    debug:   bool              = False
    include: PoolFilter | None = None
    exclude: PoolFilter        = Field(default_factory=PoolFilter)

    # ── Validators ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_include_is_populated(self) -> PoolDefinition:
        """
        Reject an `include` block that populates no fields.

        See `EmptyPoolFilterError` — the block claims "only matches get
        in" while offering nothing to match, so it is always a config
        mistake rather than a shorthand for "everything".
        """
        if self.include is not None and self.include.is_empty:
            raise EmptyPoolFilterError(self.id)
        return self

    @model_validator(mode="after")
    def validate_filters_do_not_cancel_out(self) -> PoolDefinition:
        """
        Reject filters that leave a field admitting nothing.

        Only a total overlap qualifies: every value `include` offers on a
        field is also excluded, so that field can never match and the pool
        is guaranteed empty. v1 raised on *any* shared value, which made
        the ordinary narrowing idiom — include a family of rarities, then
        exclude one of them — impossible to express.
        """
        if self.include is None:
            return self

        cancelled: dict[str, frozenset] = {}

        for name in type(self.include).model_fields:
            offered = self.include.values_on(name)
            if not offered:
                continue
            removed = self.exclude.values_on(name)
            if offered <= removed:
                cancelled[name] = offered

        if cancelled:
            raise PoolFilterOverlapError(self.id, cancelled)

        return self
