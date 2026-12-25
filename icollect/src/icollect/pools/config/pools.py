from __future__ import annotations
from typing import TYPE_CHECKING

from pydantic import (
    model_validator,
    PrivateAttr,
    BaseModel,
    Field,
)
from utils.pydantic import validate_unique

from ..errors import DuplicatePoolIDError

from .definition import PoolDefinition

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "PoolsConfig",
)


class PoolsConfig(BaseModel):
    """
    Top-level pool configuration — every system-defined pool, plus the
    global build behavior shared across all of them.

    Loaded as part of `ICollectConfig`, which resolves `config/pools.yml`
    and substitutes its contents here. v1 also carried its own
    `PoolsConfig.load(root)` plus a hardcoded `PATH` pointing at that same
    file; nothing ever called it, and it duplicated the path the index
    file already owns. Dropped — this is a plain, file-agnostic model like
    `CatalogConfig`.

    Attributes
    ----------
    prune_zeros : `bool`
        - `True`: prints with zero final odds are dropped from the built
          `PrintPool`, reducing its footprint on prints that could never
          be rolled.
        - `False`: every eligible print stays, so the full catalog is
          visible for calibration and debugging. Rolling is unaffected
          either way — `PrintPool` never rolls a zero-odds print.
    strict_validation : `bool`
        - `True`: a definition that resolves to no drawable print raises
          `EmptyPoolError` at build time.
        - `False`: logs a warning, which is what you want while a new
          definition is still being written.
    warn_odds_deviation : `float` | `None`
        Log a warning when a pool's odds sum further than this from 1.0.
        A pool's prints should account for all of the probability mass, so
        a deviation means weights or rarity chances are mis-authored
        somewhere — most often a set whose rarity chances do not add up to
        100. `None` disables the check. Modelled on `CatalogConfig`'s
        `warn_above_mb`: a calibration figure worth surfacing once at
        startup rather than discovering from odd draw rates later.
    definitions : `list[PoolDefinition]`
        Every system-defined pool. Built once at startup by
        `PoolManager.build`, one `PrintPool` per entry.
    """

    prune_zeros:         bool                 = True
    strict_validation:   bool                 = True
    warn_odds_deviation: float | None         = 0.01
    definitions:         list[PoolDefinition] = Field(default_factory=list)

    # An id-keyed view of `definitions`, built once. v1's manager scanned
    # the list linearly for every lookup, through a `_get_definition`
    # helper its own public `generate_report` did not call.
    _by_id: dict[str, PoolDefinition] = PrivateAttr(default_factory=dict)

    def model_post_init(self, _context: Any, /) -> None:
        self._by_id = {defn.id: defn for defn in self.definitions}

    # ── Validators ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_unique_ids(self) -> PoolsConfig:
        """
        Ensure no two pool definitions share the same id.

        Ids key the built pools and are referenced from `bot.draw`, so a
        duplicate silently drops one definition's pool rather than failing.
        """
        validate_unique(
            self.definitions,
            key=lambda defn: defn.id,
            exception=DuplicatePoolIDError,
        )
        return self

    # ── Access ────────────────────────────────────────────────────────────────

    @property
    def pool_ids(self) -> tuple[str, ...]:
        """Every defined pool id, in definition order."""
        return tuple(self._by_id)

    def definition(self, pool_id: str, /) -> PoolDefinition | None:
        """
        Return the definition registered under `pool_id`.

        Parameters
        ----------
        pool_id : `str`
            The pool to look up.

        Returns
        -------
        `PoolDefinition` | `None`
            The matching definition, or None if nothing defines that id.
        """
        return self._by_id.get(pool_id)
