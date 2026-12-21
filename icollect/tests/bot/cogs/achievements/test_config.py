from __future__ import annotations
from pathlib import Path

from pydantic import ValidationError
import pytest
import yaml

from bot.cogs.achievements import AchievementsCogConfig

from .conftest import build_config


SHIPPED = Path("config/discord/achievements.yml")


# The client's half of achievements is the switch and nothing else.
# Every achievement the game defines is `AchievementsAPIConfig`, and
# `tests/api/achievements/test_config.py` is where the shipped
# definitions are pinned.


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_switch_is_on() -> None:
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    assert AchievementsCogConfig.model_validate(raw).enabled is True


# ── The Switch ────────────────────────────────────────────────────────────────

def test_a_section_without_the_switch_is_refused() -> None:
    # Every other feature's switch is required rather than defaulted,
    # so whether achievements are offered is answered by the file.
    with pytest.raises(ValidationError, match="enabled"):
        AchievementsCogConfig.model_validate({})


def test_the_switch_is_the_whole_section() -> None:
    # The definitions moved to `config/api/achievements.yml`, so a
    # second field here would be a drawing decision nobody has made.
    assert list(AchievementsCogConfig.model_fields) == ["enabled"]


def test_the_switch_can_be_turned_off() -> None:
    assert build_config(enabled=False).enabled is False
