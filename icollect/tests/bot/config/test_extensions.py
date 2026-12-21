from __future__ import annotations
import pytest

from bot.config.extensions import ExtensionLoaderConfig


# ── Packages ──────────────────────────────────────────────────────────────────

def test_packages_survives_validation_unchanged() -> None:
    config = ExtensionLoaderConfig.model_validate({"packages": ["bot.cogs"]})

    assert config.packages == ["bot.cogs"]


def test_duplicate_package_raises() -> None:
    with pytest.raises(ValueError):
        ExtensionLoaderConfig.model_validate({"packages": ["bot.cogs", "bot.cogs"]})


# ── Excluded ──────────────────────────────────────────────────────────────────

def test_null_excluded_becomes_an_empty_set() -> None:
    config = ExtensionLoaderConfig.model_validate({"packages": [], "excluded": None})

    assert config.excluded == set()


def test_excluded_survives_validation_as_a_set() -> None:
    config = ExtensionLoaderConfig.model_validate({"packages": [], "excluded": ["draw"]})

    assert config.excluded == {"draw"}


def test_duplicate_excluded_raises() -> None:
    with pytest.raises(ValueError):
        ExtensionLoaderConfig.model_validate({"packages": [], "excluded": ["draw", "draw"]})


# ── Load First ────────────────────────────────────────────────────────────────

def test_null_load_first_becomes_an_empty_list() -> None:
    config = ExtensionLoaderConfig.model_validate({"packages": [], "load_first": None})

    assert config.load_first == []


def test_load_first_survives_validation_unchanged() -> None:
    config = ExtensionLoaderConfig.model_validate({"packages": [], "load_first": ["accounts"]})

    assert config.load_first == ["accounts"]


def test_duplicate_load_first_raises() -> None:
    with pytest.raises(ValueError):
        ExtensionLoaderConfig.model_validate({"packages": [], "load_first": ["accounts", "accounts"]})
