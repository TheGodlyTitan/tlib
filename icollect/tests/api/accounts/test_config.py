from __future__ import annotations
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from lib.enums import Currency

from api.accounts import (
    RegistrationConfig,
    StatusCacheConfig,
    AccountsAPIConfig,
    AutoPurgeConfig,
    DeletionConfig,
)


SHIPPED = Path("config/api/accounts.yml")


def _purge_fields(**overrides) -> dict:
    return {
        "enabled":        True,
        "interval_hours": 24.0,
        "retention_days": 7,
        "batch_size":     None,
        "max_failures":   None,
        "dry_run":        False,
        "on_startup":     False,
    } | overrides


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_config_validates() -> None:
    # The file the bot actually loads. Every field is required, so a
    # field added to the model without a key added here fails right
    # here rather than at the next startup.
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    config = AccountsAPIConfig.model_validate(raw)

    assert config.cache.enabled is True


def test_the_shipped_config_populates_every_section() -> None:
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    config = AccountsAPIConfig.model_validate(raw)

    for section in ("cache", "auto_purge", "registration", "deletion"):
        assert getattr(config, section) is not None, section


def test_the_shipped_retention_matches_what_the_embed_advertises() -> None:
    # `AccountDeletedEmbed` defaults to 7 days, and the sweep is what
    # enforces the deadline it shows.
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    assert AccountsAPIConfig.model_validate(raw).auto_purge.retention_days == 7


# ── Auto Purge ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "field", ["interval_hours", "retention_days", "batch_size", "max_failures"]
)
def test_auto_purge_rejects_non_positive_bounds(field: str) -> None:
    with pytest.raises(ValidationError):
        AutoPurgeConfig(**_purge_fields(**{field: 0}))


@pytest.mark.parametrize("field", ["batch_size", "max_failures"])
def test_null_means_no_cap(field: str) -> None:
    # Where a field's absence is meaningful, it is stated explicitly as
    # null rather than omitted.
    config = AutoPurgeConfig(**_purge_fields(**{field: None}))

    assert getattr(config, field) is None


def test_auto_purge_requires_every_field() -> None:
    # No implicit defaults — an omitted key is an error, not a silent
    # fallback.
    with pytest.raises(ValidationError):
        AutoPurgeConfig(enabled=True)


# ── Status Cache ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("field", ["ttl_seconds", "max_entries"])
def test_the_cache_rejects_non_positive_bounds(field: str) -> None:
    fields = {"enabled": True, "ttl_seconds": 30.0, "max_entries": 10}

    with pytest.raises(ValidationError):
        StatusCacheConfig(**(fields | {field: 0}))


def test_the_cache_requires_every_field() -> None:
    with pytest.raises(ValidationError):
        StatusCacheConfig(enabled=True)


# ── Registration ──────────────────────────────────────────────────────────────

def test_starting_balances_coerce_to_currencies() -> None:
    config = RegistrationConfig(
        starting_balances={"coin": 100}, starting_items=None
    )

    assert config.starting_balances == {Currency.COIN: 100}


def test_starting_balances_reject_an_unknown_currency() -> None:
    with pytest.raises(ValidationError):
        RegistrationConfig(
            starting_balances={"doubloons": 100},
            starting_items=None,
        )


def test_starting_balances_reject_a_negative_amount() -> None:
    with pytest.raises(ValidationError):
        RegistrationConfig(
            starting_balances={"coin": -1},
            starting_items=None,
        )


def test_starting_balances_default_to_nothing() -> None:
    config = RegistrationConfig()

    assert config.starting_balances == {}


def test_a_zero_starting_balance_is_allowed() -> None:
    # Allowed in config and skipped at write time, so no row is created for
    # a currency the player never earned.
    config = RegistrationConfig(
        starting_balances={"gold": 0}, starting_items=None
    )

    assert config.starting_balances == {Currency.GOLD: 0}


# ── Deletion ──────────────────────────────────────────────────────────────────

def test_purge_mode_defaults_to_off() -> None:
    assert DeletionConfig().purge_mode is False
