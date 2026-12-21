"""
`IconRegistry`'s enum-keyed storage: exhaustive vs. opt-in coverage, Case A
(placeholder) vs. Case B (missing), `IconsConfig.on_missing`, and that a
failed reload leaves the previous icons serving.
"""
from __future__ import annotations
from enum import StrEnum, auto
from typing import TYPE_CHECKING
from pathlib import Path
import logging

import pytest
import yaml

from bot.icons import IconRegistry
from bot.config.icons import IconsConfig
from bot.errors import IconError
from lib.enums import CopyGrade

if TYPE_CHECKING:
    from discord import Emoji


LOGGER = "bot.icons.registry"

FALLBACK_ID = 100_000_000_000_000_001
RED_ID      = 100_000_000_000_000_002
GREEN_ID    = 100_000_000_000_000_003
BLUE_ID     = 100_000_000_000_000_004


class Color(StrEnum):
    """A small stand-in domain — the production enums are exercised by
    the real `config/icons/enums.yml` at startup, not by this suite."""

    RED   = auto()
    GREEN = auto()
    BLUE  = auto()


# ── Doubles ───────────────────────────────────────────────────────────────────

class FakeEmoji:
    """Stands in for `discord.Emoji` — only `.id` is ever read here."""

    def __init__(self, id: int) -> None:
        self.id = id

    def __str__(self) -> str:
        return f":emoji_{self.id}:"


class FakeBot:
    """Stands in for `BotClient` — only the icon-loading surface is read."""

    def __init__(self, config: IconsConfig, emoji_ids: list[int]) -> None:
        self.config = _Config(config)
        self._emojis = [FakeEmoji(id) for id in emoji_ids]

    async def fetch_application_emojis(self) -> list[Emoji]:
        return self._emojis


class _Config:
    def __init__(self, icons: IconsConfig) -> None:
        self.icons = icons


# ── Helpers ───────────────────────────────────────────────────────────────────

def write_yaml(path: Path, data: dict) -> None:
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def make_registry(
    icons_dir:   Path,
    *,
    on_missing: str       = "warn",
    emoji_ids:  list[int] = (FALLBACK_ID, RED_ID, GREEN_ID, BLUE_ID),
) -> IconRegistry:
    config = IconsConfig(path=icons_dir, fallback_id=FALLBACK_ID, on_missing=on_missing)
    return IconRegistry(FakeBot(config, list(emoji_ids)))


@pytest.fixture
def icons_dir(tmp_path: Path) -> Path:
    """
    `IconsConfig.path` — scanned for free-text namespace files. A
    registered enum's own file lives beside it, not inside it, the same
    as an extension's `icons.yml` lives in its own package rather than
    `config/icons/`; putting both in one directory would make the
    free-text scan load the enum file a second time as a namespace.
    """
    directory = tmp_path / "icons"
    directory.mkdir()
    return directory


@pytest.fixture
def color_file(tmp_path: Path) -> Path:
    return tmp_path / "color.yml"


# ── Exhaustive coverage ──────────────────────────────────────────────────────

async def test_exhaustive_domain_resolves_every_member(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {
        "red": RED_ID, "green": GREEN_ID, "blue": BLUE_ID,
    })
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file)

    await registry.load()

    assert str(registry.get_enum(Color.RED))   == ":emoji_100000000000000002:"
    assert str(registry.get_enum(Color.GREEN)) == ":emoji_100000000000000003:"
    assert registry.coverage.placeholder_count == 0
    assert registry.coverage.missing_count     == 0


async def test_explicit_null_is_a_placeholder_not_missing(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {
        "red": RED_ID, "green": GREEN_ID, "blue": None,
    })
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file)

    await registry.load()

    assert registry.coverage.placeholders[Color] == (Color.BLUE,)
    assert registry.coverage.missing_count == 0
    assert str(registry.get_enum(Color.BLUE)) == str(registry.fallback)


async def test_unresolvable_id_is_a_placeholder_not_missing(
    icons_dir: Path, color_file: Path,
) -> None:
    """
    An id Discord no longer recognises is Case A, same as an explicit
    null — the author tried, the art just isn't live. Only a key with no
    entry at all is Case B.
    """
    write_yaml(color_file, {
        "red": RED_ID, "green": GREEN_ID, "blue": 999_999_999_999_999_999,
    })
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file)

    await registry.load()

    assert registry.coverage.placeholders[Color] == (Color.BLUE,)
    assert registry.coverage.missing_count == 0


async def test_missing_key_reports_under_warn_without_raising(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID, "green": GREEN_ID})
    registry = make_registry(icons_dir, on_missing="warn")
    registry.register(Color, path=color_file)

    await registry.load()

    assert registry.coverage.missing[Color] == (Color.BLUE,)
    assert str(registry.get_enum(Color.BLUE)) == str(registry.fallback)


async def test_a_missing_member_warns_once_naming_its_domain(
    icons_dir:  Path,
    color_file: Path,
    caplog:     pytest.LogCaptureFixture,
) -> None:
    """
    `IconsConfig.on_missing: "warn"` reached no log call at all, so the
    documented mode warned nobody. The count is per load, not per
    member: a domain short five keys is one record, not five.
    """
    write_yaml(color_file, {"red": RED_ID, "green": GREEN_ID})
    registry = make_registry(icons_dir, on_missing="warn")
    registry.register(Color, path=color_file)

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        await registry.load()

    records = [r.getMessage() for r in caplog.records if r.name == LOGGER]
    assert records == ["No icon entry for 1 expected member(s) in Color."]


async def test_missing_key_raises_under_raise(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID, "green": GREEN_ID})
    registry = make_registry(icons_dir, on_missing="raise")
    registry.register(Color, path=color_file)

    with pytest.raises(IconError):
        await registry.load()


# ── Opt-in coverage ───────────────────────────────────────────────────────────

async def test_opt_in_domain_does_not_report_unlisted_members(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID})
    registry = make_registry(icons_dir, on_missing="raise")
    registry.register(Color, path=color_file, coverage="opt_in")

    await registry.load()

    assert registry.coverage.missing_count == 0
    assert str(registry.get_enum(Color.RED)) == ":emoji_100000000000000002:"


async def test_opt_in_domain_has_no_entry_for_an_unlisted_member(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID})
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file, coverage="opt_in")

    await registry.load()

    assert str(registry.get_enum(Color.GREEN)) == str(registry.fallback)


# ── A file shared by several domains ─────────────────────────────────────────

async def test_section_selects_one_domain_out_of_a_shared_file(icons_dir: Path) -> None:
    write_yaml(icons_dir / "enums.yml", {
        "color": {"red": RED_ID, "green": GREEN_ID, "blue": BLUE_ID},
    })
    registry = make_registry(icons_dir)
    registry.register(Color, path=icons_dir / "enums.yml", section="color")

    await registry.load()

    assert str(registry.get_enum(Color.RED)) == ":emoji_100000000000000002:"


# ── Reload ────────────────────────────────────────────────────────────────────

async def test_reload_replays_the_same_registration(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID, "green": GREEN_ID, "blue": BLUE_ID})
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file)

    await registry.load()
    await registry.load()

    assert str(registry.get_enum(Color.RED)) == ":emoji_100000000000000002:"


async def test_failed_reload_leaves_the_previous_icons_serving(
    icons_dir: Path, color_file: Path,
) -> None:
    write_yaml(color_file, {"red": RED_ID, "green": GREEN_ID, "blue": BLUE_ID})
    registry = make_registry(icons_dir)
    registry.register(Color, path=color_file)
    await registry.load()

    color_file.unlink()

    with pytest.raises(FileNotFoundError):
        await registry.load()

    assert str(registry.get_enum(Color.RED)) == ":emoji_100000000000000002:"
    assert registry.coverage.missing_count == 0


# ── Fallback ──────────────────────────────────────────────────────────────────

async def test_load_raises_if_the_fallback_emoji_is_not_fetched(icons_dir: Path) -> None:
    registry = make_registry(icons_dir, emoji_ids=[RED_ID])  # fallback id absent

    with pytest.raises(IconError):
        await registry.load()
