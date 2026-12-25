from __future__ import annotations

from pydantic import (
    field_validator,
    BaseModel,
    Field,
)

from lib.enums import Currency
from lib.types import CurrencyAmounts


__all__ = (
    "StatusCacheConfig",
    "AutoPurgeConfig",
    "RegistrationConfig",
    "DeletionConfig",
    "AccountsAPIConfig",
)


class StatusCacheConfig(BaseModel):
    """
    Configuration for the account-status cache.

    Attributes
    ----------
    enabled : `bool`
        Whether statuses are cached at all. False makes every account
        check a database read, which is what to fall back to if a status
        ever looks wrong.
    ttl_seconds : `float`
        How long a cached status stays usable, and so how long a status
        changed without going through `AccountService` can read wrong.
    max_entries : `int`
        Cap on cached players, a bound on memory rather than a policy
        anything depends on.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:     bool
    ttl_seconds: float = Field(gt=0)
    max_entries: int   = Field(gt=0)


class AutoPurgeConfig(BaseModel):
    """
    Configuration for the retention sweep.

    Every field is required — there are no implicit defaults. Where a
    field's absence would be meaningful, express it explicitly with
    `null`, not by omitting the key.

    Attributes
    ----------
    enabled : `bool`
        Whether purge-eligible accounts are purged automatically by a
        scheduled job, or only flagged and left for an admin to purge
        manually.
    interval_hours : `float`
        How often the sweep checks for eligible accounts. Only used
        when `enabled` is True.
    retention_days : `int`
        Days after a player deletes their account before it becomes
        purge-eligible, and the restore deadline
        `AccountDeletedEmbed` advertises, so the two cannot disagree.
    batch_size : `int` | `None`
        Maximum number of accounts purged per sweep. `null` means no cap
        — every eligible account is purged in one run.
    max_failures : `int` | `None`
        How many failures to tolerate in one sweep before abandoning it.
        `null` means never give up early.
    dry_run : `bool`
        If True, the sweep logs which accounts would be purged without
        actually deleting anything.
    on_startup : `bool`
        If True, the first sweep runs immediately when the job starts. If
        False, the job waits one full `interval_hours` before its first
        run.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:        bool
    interval_hours: float      = Field(gt=0)
    retention_days: int        = Field(gt=0)
    batch_size:     int | None = Field(gt=0)
    max_failures:   int | None = Field(gt=0)
    dry_run:        bool
    on_startup:     bool


class RegistrationConfig(BaseModel):
    """
    What a new account is given.

    The grant itself; the switch that opens registration is
    `AccountsCogConfig.registration`.

    Attributes
    ----------
    starting_balances : `CurrencyAmounts`
        Currency amounts granted on registration. An unlisted currency
        gets no balance row and reads as zero until first use.
    starting_items : `list[str]` | `None`
        **WARNING** Not implemented. Reserved for the item system.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    starting_balances: CurrencyAmounts  = Field(default_factory=dict)
    starting_items:    list[str] | None = None

    # ── Validation ────────────────────────────────────────────────────────────

    @field_validator("starting_balances")
    @classmethod
    def validate_starting_balances(
        cls,
        value: CurrencyAmounts,
    ) -> CurrencyAmounts:
        """
        Validate that `starting_balances` uses real currencies and no
        negative amounts.

        Raises
        ------
        `ValueError`
            If any key isn't a `Currency`, or any amount is negative.
        """
        invalid_keys = [c for c in value if not isinstance(c, Currency)]
        if invalid_keys:
            raise ValueError(
                f"starting_balances has invalid currencies: {invalid_keys}"
            )

        negative = {c: amount for c, amount in value.items() if amount < 0}
        if negative:
            raise ValueError(
                f"starting_balances cannot be negative: {negative}"
            )

        return value


class DeletionConfig(BaseModel):
    """
    What a deletion does to the account.

    The shape a deletion takes once asked for; whether a player may ask
    is `AccountsCogConfig.deletion`.

    Attributes
    ----------
    purge_mode : `bool`
        If True, a deletion purges immediately and irreversibly rather
        than soft-deleting into the retention window `auto_purge` later
        sweeps. The account cannot be restored afterwards, and
        `DeleteAccountModal` says so before the player confirms.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    purge_mode: bool = False


class AccountsAPIConfig(BaseModel):
    """
    The account rules the API reads: what a registration grants, what a
    deletion does, the status cache and retention.

    The switches — whether registration is open, whether a player may
    delete or restore — are a client's own and stay on
    `AccountsCogConfig`.

    Attributes
    ----------
    cache : `StatusCacheConfig`
        The account-status cache every gated command reads.
    auto_purge : `AutoPurgeConfig`
        The retention policy, and the sweep that enforces it.
    registration : `RegistrationConfig`
        What a new account is granted.
    deletion : `DeletionConfig`
        What a deletion does to the account.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    cache:        StatusCacheConfig
    auto_purge:   AutoPurgeConfig
    registration: RegistrationConfig
    deletion:     DeletionConfig
