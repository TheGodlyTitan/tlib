from __future__ import annotations
from typing import TYPE_CHECKING

from errors import (
    iCollectException, 
    ConfigError,
)

if TYPE_CHECKING:
    from typing import (
        Collection,
        Mapping, 
        Iterable
    )


__all__ = (
    "PoolError",
    "PoolConfigError",
    "DuplicatePoolIDError",
    "EmptyPoolFilterError",
    "PoolFilterOverlapError",
    "EmptyPoolError",
    "UnknownPoolError",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class PoolError(iCollectException):
    """
    Base class for all draw-pool errors.
    """

# ── Configuration ─────────────────────────────────────────────────────────────

class PoolConfigError(PoolError, ConfigError):
    """
    Base class for every pools config error.

    Deliberately both a `PoolError` and a `ConfigError`. v1 rooted its
    config errors at `ConfigError` alone and its runtime error at bare
    `Exception`, so no single `except` caught the pool layer: startup's
    `except PoolError` in `__main__` missed every one of them. A pool
    config error is genuinely both things — it belongs to this layer and
    it is a config fault — and saying so once here is what lets a caller
    catch it by whichever axis it cares about.
    """

 
class DuplicatePoolIDError(PoolConfigError):
    """
    Raised when two or more pool definitions share the same id.

    Parameters
    ----------
    pool_id : `str`
        The id that appears more than once across
        `PoolsConfig.definitions`.
    """

    def __init__(self, pool_id: str) -> None:
        self.pool_id = pool_id
        super().__init__(f"Duplicate pool id {pool_id!r} — pool ids must be unique")


class EmptyPoolFilterError(PoolConfigError):
    """
    Raised when a definition declares an `include` block that populates
    no fields.

    An empty `include` is ambiguous: written down it reads as "include
    everything", but the block's contract is "start from nothing, only
    matches get in", which would admit no print at all. v1 documented
    this as rejected at build time and never checked it — an empty
    include silently behaved as "match everything", the opposite of what
    it claims. Omit the block to start from the whole catalog.

    Parameters
    ----------
    pool_id : `str`
        The id of the pool whose include block is empty.
    """

    def __init__(self, pool_id: str) -> None:
        self.pool_id = pool_id
        super().__init__(
            f"Pool {pool_id!r}: 'include' is present but populates no fields — "
            f"omit it entirely to start from the whole catalog"
        )


class PoolFilterOverlapError(PoolConfigError):
    """
    Raised when a definition's `include` and `exclude` cancel each other
    out on a field, leaving it admitting nothing.

    Only a *total* overlap is an error: every value `include` lets
    through on that field is also excluded, so the field can never
    match. A partial overlap — `include: [rare, common]` against
    `exclude: [common]` — is ordinary narrowing, and v1 rejected it,
    making a whole class of valid config unloadable.

    Parameters
    ----------
    pool_id : `str`
        The id of the pool whose filters cancel out.
    fields : `Mapping[str, Collection]`
        Field name to the values `include` offered on it, every one of
        which `exclude` removes.
    """

    def __init__(self, pool_id: str, fields: Mapping[str, Collection]) -> None:
        self.pool_id = pool_id
        self.fields  = fields
        details = ", ".join(
            f"{name}={sorted(str(v) for v in values)}"
            for name, values in fields.items()
        )
        super().__init__(
            f"Pool {pool_id!r}: exclude removes every value include offers on "
            f"{details} — this pool can never match a print"
        )


# ── Runtime ───────────────────────────────────────────────────────────────────

class EmptyPoolError(PoolError):
    """
    Raised when a pool holds no drawable print — either nothing survived
    its filters, or everything that did has zero odds.

    Parameters
    ----------
    pool_id : `str`
        The id of the pool that was empty.
    """

    def __init__(self, pool_id: str) -> None:
        self.pool_id = pool_id
        super().__init__(f"Pool {pool_id!r} has no drawable prints")


class UnknownPoolError(PoolError):
    """
    Raised when a pool is asked for by an id that was never built.

    v1 let `PoolManager.get_pool` raise a bare `KeyError` holding only
    the id. A caller could not tell it apart from any other dict miss,
    and the message named neither the pool layer nor what ids do exist.

    Parameters
    ----------
    pool_id : `str`
        The id that was asked for.
    known : `Iterable[str]`
        The ids that are registered.
    """

    def __init__(self, pool_id: str, known: Iterable[str] = ()) -> None:
        self.pool_id = pool_id
        self.known   = tuple(known)
        available = ", ".join(repr(k) for k in sorted(self.known)) or "none"
        super().__init__(f"No pool registered under {pool_id!r} — available: {available}")
