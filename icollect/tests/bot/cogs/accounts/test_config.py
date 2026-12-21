from __future__ import annotations
from pathlib import Path

import yaml

from bot.cogs.accounts import AccountsCogConfig

from .conftest import build_config


SHIPPED = Path("config/discord/accounts.yml")


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_config_validates() -> None:
    # The file the bot actually loads. Every field is required, so a field
    # added to the model without a key added here fails right here rather
    # than at the next startup.
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    config = AccountsCogConfig.model_validate(raw)

    assert config.enabled is True


def test_the_shipped_config_populates_every_section() -> None:
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    config = AccountsCogConfig.model_validate(raw)

    for section in ("registration", "deletion", "restoration"):
        assert getattr(config, section) is not None, section


# ── Master Switch ─────────────────────────────────────────────────────────────

def test_the_master_switch_disables_every_action() -> None:
    config = build_config(enabled=False)

    assert config.registration.enabled is False
    assert config.deletion.enabled is False
    assert config.restoration.enabled is False


def test_the_master_switch_overrides_an_explicit_true() -> None:
    # So callers never have to check the parent flag separately.
    config = build_config(
        enabled=False, registration={"enabled": True}
    )

    assert config.registration.enabled is False


def test_an_enabled_module_leaves_sub_sections_as_written() -> None:
    config = build_config(enabled=True, deletion={"enabled": False})

    assert config.deletion.enabled is False
    assert config.registration.enabled is True


# ── Switches Only ─────────────────────────────────────────────────────────────

def test_this_half_carries_no_rules() -> None:
    # Retention is not a player-facing action: accounts already in the
    # window must still be swept while the module is switched off. Nor
    # are the starting balances or purge mode — a second client grants
    # and deletes the same way. All four are on `APIConfig.accounts`,
    # which the master switch cannot reach at all.
    assert "auto_purge" not in AccountsCogConfig.model_fields

    assert set(AccountsCogConfig.model_fields["registration"]
               .annotation.model_fields) == {"enabled"}
    assert set(AccountsCogConfig.model_fields["deletion"]
               .annotation.model_fields) == {"enabled"}
    assert set(AccountsCogConfig.model_fields["restoration"]
               .annotation.model_fields) == {"enabled"}
