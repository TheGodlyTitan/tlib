from __future__ import annotations
from typing import TYPE_CHECKING
import inspect

from bot.cogs.achievements.commands import (
    AchievementCommands,
    COG_NAME,
)
from bot.cogs.achievements import setup
from bot.ui import (
    ProfileSection,
    ProfileEntry,
)

from .conftest import build_config

if TYPE_CHECKING:
    from .conftest import FakeBot


# The cog's own half: the switch, the profile seam, and the guarantee
# that no path through it can be aimed at somebody else. What it draws
# is `test_page.py`.


# ── Naming ────────────────────────────────────────────────────────────────────

def test_the_cog_is_named_for_its_config_section() -> None:
    # `ExtensionGate` finds the switch by resolving the extension name
    # to a field on `DiscordConfig`, and the profile resolves this cog
    # by the same name.
    assert COG_NAME == "achievements"


def test_the_command_takes_no_target() -> None:
    # The page carries the hints for what the reader has not earned.
    # The guarantee is that there is no parameter to aim at somebody
    # else, rather than a branch that refuses one.
    callback   = AchievementCommands.achievements.callback
    parameters = inspect.signature(callback).parameters

    assert list(parameters) == ["self", "interaction"]


# ── The Profile Seam ──────────────────────────────────────────────────────────

def test_the_cog_satisfies_the_section_protocol(bot: FakeBot) -> None:
    cog = AchievementCommands(bot, build_config())

    assert isinstance(cog, ProfileSection)


def test_the_section_offers_an_option_on_the_viewers_own_profile(
    bot: FakeBot,
) -> None:
    cog = AchievementCommands(bot, build_config())

    entry = cog.profile_entry(700_001, is_self=True)

    assert entry is not None
    assert entry.label == "Achievements"


def test_the_section_offers_nothing_on_somebody_elses_profile(
    bot: FakeBot,
) -> None:
    cog = AchievementCommands(bot, build_config())

    assert cog.profile_entry(700_002, is_self=False) is None


def test_the_section_offers_nothing_while_the_switch_is_off(
    bot: FakeBot,
) -> None:
    cog = AchievementCommands(bot, build_config(enabled=False))

    assert cog.profile_entry(700_001, is_self=True) is None


def test_the_switch_is_read_live(bot: FakeBot) -> None:
    # The admin panel flips it on the loaded config at runtime, so a
    # captured value would keep the option on the profile.
    config = build_config()
    cog    = AchievementCommands(bot, config)

    config.enabled = False

    assert cog.profile_entry(700_001, is_self=True) is None


# ── Setup ─────────────────────────────────────────────────────────────────────

async def test_setup_registers_the_cog(bot: FakeBot) -> None:
    from types import SimpleNamespace

    from tests.fakes import discord_sections

    bot.app_config = SimpleNamespace(discord=discord_sections(
        achievements = build_config(),
    ))

    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], AchievementCommands)
