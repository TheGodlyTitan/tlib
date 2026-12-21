from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import logging
import json

import pytest
import yaml

from config.loaders import (
    compose_yaml,
    compose_json,
)
from config import (
    ICollectConfig,
    DiscordConfig,
)
from errors import ConfigError
from utils.pydantic import Range

if TYPE_CHECKING:
    from typing import Any


_SHIPPED = Path(__file__).resolve().parents[2] / "config" / "icollect.yml"
"""The index the application actually ships, untouched by this phase."""


# The smallest mapping that validates. Written out rather than read off
# `config/` so this suite proves the one thing phase 3 bought: a config
# can be built with no file on disk anywhere.
def _settings() -> dict[str, Any]:
    return {
        "logging": {
            "level": "INFO",
            "handlers": {
                "console": {"enabled": False, "level": "INFO"},
                "file": {
                    "enabled":      False,
                    "level":        "INFO",
                    "path":         "test.log",
                    "max_bytes":    1_000,
                    "backup_count": 1,
                },
            },
        },
        "database": {
            "url":          "sqlite+aiosqlite:///:memory:",
            "pool_size":    5,
            "echo":         False,
            "auto_migrate": False,
        },
        "pools":   {},
        "bot": {
            "token":     "a-token",
            "owner_ids": [300011770540589058],
            "commands":  {},
            "extensions": {"packages": ["bot.cogs"]},
            "icons": {
                "path":        "config/icons",
                "fallback_id": 1497487576884318229,
            },
        },
        "api": {
            "content": {"sync": {"source": "data/content"}},
            "economy": {
                "flush_seconds": 30.0,
                "max_batch":     100,
                "max_entries":   1000,
            },
        },
    }


@pytest.fixture
def settings() -> dict[str, Any]:
    """
    The minimum valid config, as a plain mapping.
    """
    return _settings()


def _write_index(root: Path, settings: dict[str, Any], suffix: str) -> Path:
    """
    Lay a composed mapping out on disk the way `config/` is laid out.
    """
    root.mkdir(parents=True, exist_ok=True)
    dump  = yaml.safe_dump if suffix == "yml" else json.dumps
    index: dict[str, Any] = {}

    nested = ("discord", "api")

    for name, section in settings.items():
        if name in nested:
            continue
        path = root / f"{name}.{suffix}"
        path.write_text(dump(section), encoding="utf-8")
        index[name] = path.name

    for domain in nested:
        folder = root / domain
        folder.mkdir(exist_ok=True)
        index[domain] = {}
        for name, section in settings.get(domain, {}).items():
            path = folder / f"{name}.{suffix}"
            path.write_text(dump(section), encoding="utf-8")
            index[domain][name] = f"{domain}/{path.name}"

    path = root / f"icollect.{suffix}"
    path.write_text(dump(index), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    # `compose_*` reads both out of the environment, because each
    # embeds a secret and neither is ever written to a config file.
    monkeypatch.setenv("ICOLLECT_DISCORD_TOKEN", "a-token")
    monkeypatch.setenv(
        "ICOLLECT_DATABASE_URL", "sqlite+aiosqlite:///:memory:",
    )


# ── from_dict Needs No File ───────────────────────────────────────────────────

def test_from_dict_builds_a_config_with_no_file_on_disk(
    settings: dict[str, Any],
) -> None:
    config = ICollectConfig.from_dict(settings)

    assert config.database.url == "sqlite+aiosqlite:///:memory:"
    assert config.bot.token    == "a-token"
    assert config.logging.level == logging.INFO


def test_from_dict_reads_no_environment_variable(
    settings:    dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The primitive validates and does nothing else, so the two
    # credentials are expected to be in the mapping already.
    monkeypatch.delenv("ICOLLECT_DISCORD_TOKEN")
    monkeypatch.delenv("ICOLLECT_DATABASE_URL")

    assert ICollectConfig.from_dict(settings).bot.token == "a-token"


def test_from_dict_raises_config_error_on_an_invalid_mapping(
    settings: dict[str, Any],
) -> None:
    settings["api"]["economy"]["max_batch"] = "not a number"

    with pytest.raises(ConfigError, match="Invalid config"):
        ICollectConfig.from_dict(settings)


def test_from_dict_still_runs_the_cross_section_pool_check() -> None:
    # The one validator that spans two sections: a draw naming a pool
    # `pools.yml` never defined. It has to survive the split, or the
    # check that catches a typo'd pool id only runs for YAML callers.
    # Built off the shipped sections, because the validator runs after
    # every field has validated and a partial draw never reaches it.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["draw"]["pool_id"] = "nonexistent"

    with pytest.raises(ConfigError, match="referenced but not defined"):
        ICollectConfig.from_dict(raw)


def test_the_grading_slot_count_is_bounded_by_one_select() -> None:
    # The second cross-section validator, and the same situation as the
    # wishlist cap: the slot count is a game rule, the 25-option
    # ceiling is this client's select limit, and the board acts on slot
    # `n` through option `n`. `GradingAPIConfig` alone accepts 26, so
    # this is the only thing that refuses it.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["grading"]["slots"] = 26

    with pytest.raises(ConfigError, match="one Discord select holds"):
        ICollectConfig.from_dict(raw)


def test_the_grading_bound_passes_with_no_grading_section() -> None:
    raw = compose_yaml(_SHIPPED)
    del raw["api"]["grading"]

    assert ICollectConfig.from_dict(raw).api.grading is None


# ── The Dailies Figures ───────────────────────────────────────────────────────

def test_a_streak_tier_below_two_days_is_refused() -> None:
    # A streak of one day is not a streak, and the floor is on the key
    # rather than checked by whatever reads the ladder.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["streaks"][1] = {"xp": 10}

    with pytest.raises(ConfigError, match="Invalid config"):
        ICollectConfig.from_dict(raw)


def test_a_milestone_below_one_claim_is_refused() -> None:
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["milestones"][0] = {"xp": 10}

    with pytest.raises(ConfigError, match="Invalid config"):
        ICollectConfig.from_dict(raw)


def test_a_reward_that_pays_nothing_is_refused() -> None:
    # An entry paying none of the three kinds is a typo, and the one
    # shape that would otherwise load and quietly pay zero.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["streaks"][7] = {}

    with pytest.raises(ConfigError, match="pays nothing"):
        ICollectConfig.from_dict(raw)


def test_a_card_reward_above_the_cap_is_refused() -> None:
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["milestones"][15]["cards"]["count"] = 6

    with pytest.raises(ConfigError, match="Invalid config"):
        ICollectConfig.from_dict(raw)


def test_a_card_reward_naming_an_undefined_pool_is_refused() -> None:
    # The third cross-section validator case: `dailies` names a pool
    # the same way `draw` does, so the same check has to see both.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["milestones"][15]["cards"]["pool"] = "nonexistent"

    with pytest.raises(ConfigError, match="referenced but not defined"):
        ICollectConfig.from_dict(raw)


def test_the_pool_check_passes_with_no_dailies_section() -> None:
    raw = compose_yaml(_SHIPPED)
    del raw["api"]["dailies"]

    assert ICollectConfig.from_dict(raw).api.dailies is None


def test_a_bare_amount_authors_the_same_range_as_an_explicit_one() -> None:
    # `20` and `{min: 20, max: 20}` are one figure written two ways,
    # which is what lets a fixed tier skip the pair form.
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["reward"]["xp"] = 20
    bare = ICollectConfig.from_dict(raw).api.dailies

    raw["api"]["dailies"]["reward"]["xp"] = {"min": 20, "max": 20}
    explicit = ICollectConfig.from_dict(raw).api.dailies

    assert bare is not None and explicit is not None
    assert bare.reward.xp == explicit.reward.xp == Range(min=20, max=20)


def test_a_pair_authors_the_range_it_spans() -> None:
    raw = compose_yaml(_SHIPPED)
    raw["api"]["dailies"]["reward"]["xp"] = [20, 40]

    dailies = ICollectConfig.from_dict(raw).api.dailies

    assert dailies is not None
    assert dailies.reward.xp == Range(min=20, max=40)


# ── The Readers Agree With The Primitive ──────────────────────────────────────

def test_from_yaml_and_from_dict_agree_for_the_same_data(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "yml")

    assert ICollectConfig.from_yaml(index) == ICollectConfig.from_dict(settings)


def test_from_json_and_from_yaml_agree_for_the_same_data(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    # JSON costs one line because the index names sections and paths,
    # and nothing about that shape belongs to YAML.
    from_yaml = ICollectConfig.from_yaml(
        _write_index(tmp_path / "y", settings, "yml"),
    )
    from_json = ICollectConfig.from_json(
        _write_index(tmp_path / "j", settings, "json"),
    )

    assert from_yaml == from_json


# ── Composition Is Input Only ─────────────────────────────────────────────────

def test_compose_yaml_validates_nothing(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    settings["api"]["economy"]["max_batch"] = "not a number"
    index = _write_index(tmp_path, settings, "yml")

    raw = compose_yaml(index)

    assert raw["api"]["economy"]["max_batch"] == "not a number"


def test_compose_yaml_fills_both_credentials_from_the_environment(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    settings["bot"].pop("token")
    settings["database"].pop("url")
    index = _write_index(tmp_path, settings, "yml")

    raw = compose_yaml(index)

    assert raw["bot"]["token"]    == "a-token"
    assert raw["database"]["url"] == "sqlite+aiosqlite:///:memory:"


def test_compose_yaml_names_the_missing_index(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Config index file not found"):
        compose_yaml(tmp_path / "absent.yml")


def test_compose_yaml_names_the_section_whose_file_is_missing(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "yml")
    (tmp_path / "pools.yml").unlink()

    with pytest.raises(ConfigError, match="not found for 'pools'"):
        compose_yaml(index)


def test_compose_yaml_names_the_format_in_a_parse_failure(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "yml")
    (tmp_path / "pools.yml").write_text("{ unclosed", encoding="utf-8")

    with pytest.raises(ConfigError, match="Malformed YAML"):
        compose_yaml(index)


def test_compose_json_names_json_in_a_parse_failure(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "json")
    (tmp_path / "pools.json").write_text("{ unclosed", encoding="utf-8")

    with pytest.raises(ConfigError, match="Malformed JSON"):
        compose_json(index)


def test_compose_yaml_rejects_an_index_that_is_not_a_mapping(
    tmp_path: Path,
) -> None:
    index = tmp_path / "icollect.yml"
    index.write_text("- a list\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="must be a mapping"):
        compose_yaml(index)


def test_compose_yaml_rejects_a_nested_entry_that_is_not_a_mapping(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "yml")
    data  = yaml.safe_load(index.read_text(encoding="utf-8"))
    data["discord"] = ["draw"]
    index.write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(ConfigError, match="must be a file path or a mapping"):
        compose_yaml(index)


def test_an_empty_section_file_means_no_settings(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    index = _write_index(tmp_path, settings, "yml")
    (tmp_path / "pools.yml").write_text("", encoding="utf-8")

    assert compose_yaml(index)["pools"] == {}


# ── Every Section Is Optional All The Way Down ────────────────────────────────

def test_discord_config_validates_with_every_section_absent() -> None:
    # A feature nobody wanted should not need a YAML file on disk, and
    # removing one should not break validation before the bot reaches
    # discovery. `ExtensionLoader` is what decides to skip it.
    config = DiscordConfig.model_validate({})

    assert all(
        getattr(config, name) is None
        for name in DiscordConfig.model_fields
    )


def test_an_index_naming_no_features_still_validates(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    # The namespace defaults, so a config with no features at all is a
    # valid one.
    index = _write_index(tmp_path, settings, "yml")
    data  = yaml.safe_load(index.read_text(encoding="utf-8"))
    del data["discord"]
    index.write_text(yaml.safe_dump(data), encoding="utf-8")

    config = ICollectConfig.from_yaml(index)

    assert config.discord.admin is None
    assert config.discord.draw is None


def test_an_entry_with_no_value_is_that_domain_with_no_sections(
    settings: dict[str, Any],
    tmp_path: Path,
) -> None:
    # `discord:` written with nothing under it reads as no features,
    # which is what an operator commenting the list out means by it.
    index = _write_index(tmp_path, settings, "yml")
    data  = yaml.safe_load(index.read_text(encoding="utf-8"))
    data["discord"] = None
    index.write_text(yaml.safe_dump(data), encoding="utf-8")

    assert compose_yaml(index)["discord"] == {}


# ── The Real Index Still Loads ────────────────────────────────────────────────

def test_the_shipped_config_directory_still_composes_and_validates(
) -> None:
    # `config/icollect.yml` is untouched by this phase, and this is what
    # says so. It resolves its paths relative to its own directory, so
    # the test's working directory does not matter.
    config = ICollectConfig.from_yaml(_SHIPPED)

    assert ICollectConfig.from_dict(compose_yaml(_SHIPPED)) == config
