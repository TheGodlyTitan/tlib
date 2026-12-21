from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from discord import (
    AppCommandType,
    app_commands,
)

from bot.cogs.profile.context_menu import build_profile_menu
from bot.cogs.profile.commands import ProfileCommands
from bot.cogs.profile import setup
from bot.embeds import (
    FeatureDisabledEmbed,
    ProfileEmbed,
)
from api.accounts import NotRegisteredError

from .conftest import (
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from database.types import AsyncSession


# The menu reaches none of the seams a command gets for free: no cog
# interaction_check, and no cog error handler. These tests exercise the
# guards through `_check_can_run`, which is the real predicate pipeline
# discord.py runs, rather than comparing predicate lists. What matters is
# that a refusal happens, not that two lists look alike.


@pytest.fixture
def menu(cog: ProfileCommands) -> app_commands.ContextMenu:
    """The context menu, built from the cog as `setup` builds it."""
    return build_profile_menu(cog)


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_menu_is_a_user_menu_named_for_the_action(
    menu: app_commands.ContextMenu,
) -> None:
    assert menu.name == "View Profile"
    assert menu.type is AppCommandType.user


async def test_setup_registers_the_cog_and_the_menu(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], ProfileCommands)
    assert [command.name for command in bot.tree.commands] == ["View Profile"]


# ── Guards ────────────────────────────────────────────────────────────────────

async def test_the_menu_refuses_an_invoker_with_no_account(
    menu:        app_commands.ContextMenu,
    interaction: FakeInteraction,
    other:       FakeUser,
) -> None:
    """
    The account check guards the menu as it guards the commands.

    Without it the menu would be the one entry point an unregistered
    player could browse profiles from.
    """
    with pytest.raises(NotRegisteredError):
        await menu._check_can_run(interaction)


async def test_the_menu_refuses_while_the_extension_is_disabled(
    session: AsyncSession,
    user:    FakeUser,
) -> None:
    """
    `ExtensionGate` never runs for a context menu.

    The cog mixin answers through `Cog.interaction_check`, which
    discord.py consults for a command and not for a menu, so the menu
    carries `requires_extension` instead. Without it the menu would keep
    serving profiles after an admin switched the extension off.
    """
    config = build_config(enabled=False)
    bot    = FakeBot(session, config)
    cog    = ProfileCommands(bot, config)
    menu   = build_profile_menu(cog)

    interaction = FakeInteraction(bot, user)

    assert await menu._check_can_run(interaction) is False
    assert isinstance(interaction.embed, FeatureDisabledEmbed)


async def test_the_disabled_refusal_comes_before_the_interaction_defers(
    session: AsyncSession,
    user:    FakeUser,
) -> None:
    """
    `requires_extension` is the innermost decorator, so it runs first.

    Checks run in the order they were appended, and the cheapest,
    most absolute refusal should not pay for a deferral first. It also
    puts the menu's guards in the order a slash command gets them,
    where the cog's check runs ahead of `@defer`.
    """
    config = build_config(enabled=False)
    bot    = FakeBot(session, config)
    cog    = ProfileCommands(bot, config)
    menu   = build_profile_menu(cog)

    interaction = FakeInteraction(bot, user)

    await menu._check_can_run(interaction)

    assert interaction.response.deferred is False


async def test_the_menu_defers_before_the_account_check_runs(
    menu:        app_commands.ContextMenu,
    bot:         FakeBot,
    user:        FakeUser,
    registered:  int,
) -> None:
    interaction = FakeInteraction(bot, user)

    assert await menu._check_can_run(interaction) is True
    assert interaction.response.deferred is True
    assert interaction.response.ephemeral is True


# ── Error Handling ────────────────────────────────────────────────────────────

def test_the_menu_carries_an_error_handler(
    menu: app_commands.ContextMenu,
    cog:  ProfileCommands,
) -> None:
    """
    The handler is the cog's own, and the tree reads that it exists.

    `CommandTree._call` invokes a menu's handler and then the tree's
    unconditionally, with no early return between them, so
    `ICollectTree.on_error`'s `_has_any_error_handlers` guard is the
    only thing stopping one interaction getting two replies. That guard
    reads exactly this.
    """
    assert menu.on_error is not None
    assert menu._has_any_error_handlers() is True
    assert menu.on_error.__func__ is ProfileCommands.cog_app_command_error


# ── Rendering ─────────────────────────────────────────────────────────────────

async def test_the_menu_renders_the_targets_profile(
    menu:        app_commands.ContextMenu,
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    accounts,
    registered:  int,
    other:       FakeUser,
) -> None:
    await accounts.register(other.id, {})

    await menu.callback(interaction, other)

    embed = interaction.embed
    assert isinstance(embed, ProfileEmbed)
    assert f"<@{other.id}>" in embed.description
