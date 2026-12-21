"""
What `api.leveling` promises `draw`, its second caller.

The progression lives here and `/level`, the profile button and the
`requires_unlock` check live in `bot.cogs.leveling`. These pin
the half of that split a caller depends on, and the one property that
makes this package stricter than `api.accounts`: it imports no
Discord at all.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api import leveling

if TYPE_CHECKING:
    from typing import Mapping


# ── Public Surface ────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "name",
    [
        "LevelingService",
        "PlayerProgression",
        "NextUnlock",
        "XPGrant",
        "calculate_level",
        "MAX_LEVEL",
    ],
)
def test_the_package_exports_what_its_callers_import(name: str) -> None:
    assert hasattr(leveling, name), name


def test_the_package_does_not_export_the_config() -> None:
    # `LevelingCogConfig` stays in the extension: `toggleable_extensions`
    # finds the admin switch by walking `DiscordConfig` for a field
    # with an `enabled`, and `bar_width` is a width only an embed reads.
    # The service takes the curve as a plain mapping instead.
    assert not hasattr(leveling, "LevelingCogConfig")


def test_the_service_takes_the_curve_as_a_mapping() -> None:
    # The reason this package has no config module. A test passes a
    # dict, `draw` passes `LevelingAPIConfig.unlocks`, and neither has
    # to know about the other's config.
    import inspect

    parameters = inspect.signature(leveling.LevelingService).parameters
    assert "unlocks" in parameters
    assert parameters["unlocks"].kind is inspect.Parameter.KEYWORD_ONLY


# ── Layering ──────────────────────────────────────────────────────────────────

def test_importing_the_package_pulls_in_no_discord_at_all(
    import_deltas: Mapping[str, list[str]],
) -> None:
    """
    Stricter than `api.accounts`, which needs one exception base.

    Nothing here raises from a check predicate, so nothing here needs
    `app_commands.CheckFailure`. Read off the batched probe because
    this suite has already imported discord.py by the time it gets
    here, and the probe's interpreter has not.
    """
    assert "discord" not in import_deltas["api.leveling"]


def test_importing_the_package_pulls_in_no_cog_or_bot_module(
    import_deltas: Mapping[str, list[str]],
) -> None:
    loaded = [
        key
        for key in import_deltas["api.leveling"]
        if key.startswith(("bot", "bot.cogs"))
    ]

    assert loaded == [], loaded
