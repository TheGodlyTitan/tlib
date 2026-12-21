from __future__ import annotations
from typing import TYPE_CHECKING
import inspect

from bot.cogs.leveling.commands import (
    LevelingCommands,
    COG_NAME,
)
from bot.embeds import LevelEmbed
from bot.cogs.leveling import setup
from bot.ui import (
    ProfileSection,
    ProfileEntry,
)
from database.repositories import (
    UnlockRepository,
    LevelRepository,
)
from lib.enums import Unlock

from .conftest import (
    build_cog_config,
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from database.types import AsyncSession


async def invoke(command, cog, interaction, **kwargs) -> None:
    """
    Run an app command's body, bypassing its checks.

    Calling the callback directly keeps a body test about the body,
    and sidesteps `@defer`.
    """
    await command.callback(cog, interaction, **kwargs)


# ── /level ────────────────────────────────────────────────────────────────────

async def test_level_renders_the_invokers_own_page(
    cog:         LevelingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(LevelingCommands.level, cog, interaction)

    embed = interaction.embed
    assert isinstance(embed, LevelEmbed)
    assert f"<@{registered}>" in embed.description


async def test_level_takes_no_target(cog: LevelingCommands) -> None:
    # XP is private. The guarantee is that there is no parameter to
    # aim at somebody else, rather than a branch that refuses one.
    parameters = inspect.signature(LevelingCommands.level.callback).parameters

    assert list(parameters) == ["self", "interaction"]


async def test_opening_the_page_grants_the_unlocks_already_reached(
    cog:         LevelingCommands,
    interaction: FakeInteraction,
    session:     AsyncSession,
    registered:  int,
) -> None:
    # The page is the self-healing path for a player who predates the
    # unlock table: reading it writes the rows their level has earned.
    await LevelRepository(session).add_xp(registered, 10_000)

    await invoke(LevelingCommands.level, cog, interaction)

    earned = await UnlockRepository(session).get_earned(registered)

    assert Unlock.WISHLIST in earned


# ── The Profile Section ───────────────────────────────────────────────────────

def test_the_cog_satisfies_the_profile_section_protocol(
    cog: LevelingCommands,
) -> None:
    assert isinstance(cog, ProfileSection)


def test_the_option_appears_on_the_viewers_own_profile(
    cog:  LevelingCommands,
    user: FakeUser,
) -> None:
    entry = cog.profile_entry(user.id, is_self=True)

    assert isinstance(entry, ProfileEntry)
    assert entry.label == "Level"


def test_the_option_is_absent_from_somebody_elses_profile(
    cog:   LevelingCommands,
    other: FakeUser,
) -> None:
    # The second half of the privacy guarantee. `/profile <user>` can
    # be opened against anyone, and the page behind this option shows
    # XP.
    assert cog.profile_entry(other.id, is_self=False) is None


def test_the_option_is_absent_while_the_extension_is_off(
    session: AsyncSession,
    user:    FakeUser,
) -> None:
    switch = build_cog_config(enabled=False)
    bot    = FakeBot(session, build_config(), switch)
    cog    = LevelingCommands(bot, switch)

    assert cog.profile_entry(user.id, is_self=True) is None


def test_the_switch_is_read_live(
    cog:  LevelingCommands,
    bot:  FakeBot,
    user: FakeUser,
) -> None:
    # The admin panel flips `enabled` on the loaded config at runtime,
    # so a captured value would keep answering for the state the
    # extension loaded in.
    assert cog.profile_entry(user.id, is_self=True) is not None

    bot.app_config.discord.leveling.enabled = False

    assert cog.profile_entry(user.id, is_self=True) is None


async def test_the_option_opens_the_page(
    cog:         LevelingCommands,
    interaction: FakeInteraction,
    registered:  int,
    user:        FakeUser,
) -> None:
    entry = cog.profile_entry(user.id, is_self=True)
    assert entry is not None

    await entry.on_click(interaction)

    assert isinstance(interaction.embed, LevelEmbed)


async def test_the_option_refuses_an_unregistered_viewer(
    cog:         LevelingCommands,
    interaction: FakeInteraction,
    user:        FakeUser,
) -> None:
    # A component carries no check decorators, and the profile's own
    # `is_registered` gated the profile rather than this.
    entry = cog.profile_entry(user.id, is_self=True)
    assert entry is not None

    await entry.on_click(interaction)

    assert not isinstance(interaction.embed, LevelEmbed)


# ── Registration ──────────────────────────────────────────────────────────────

async def test_setup_registers_the_cog(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], LevelingCommands)


def test_the_cog_name_is_what_the_profile_resolves(
    cog: LevelingCommands,
) -> None:
    # `profile.yml` lists this string, and `ProfileView` resolves it
    # through `bot.get_cog`. A rename with no config change is a
    # button that silently stops appearing.
    assert COG_NAME == "leveling"
    assert cog.__cog_name__ == COG_NAME
