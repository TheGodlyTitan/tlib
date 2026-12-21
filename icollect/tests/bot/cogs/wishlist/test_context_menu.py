from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from discord import (
    AppCommandType,
    app_commands,
)

from bot.cogs.wishlist.context_menu import build_wishlist_menu
from bot.cogs.wishlist.commands import WishlistCommands
from bot.cogs.wishlist import setup
from bot.embeds import (
    FeatureDisabledEmbed,
    WishlistEmbed,
)
from api.accounts import NotRegisteredError

from api.leveling import LevelingAPIConfig
from bot.cogs.wishlist import WishlistCogConfig

from .conftest import (
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from bot.cogs.leveling import LevelingCogConfig
    from api.content import Catalog
    from database.types import AsyncSession


# The menu reaches none of the seams a command gets for free: no cog
# interaction_check, and no cog error handler. These tests exercise the
# guards through `_check_can_run`, which is the real predicate pipeline
# discord.py runs, rather than comparing predicate lists. What matters is
# that a refusal happens, not that two lists look alike.


@pytest.fixture
def menu(cog: WishlistCommands) -> app_commands.ContextMenu:
    """The context menu, built from the cog as `setup` builds it."""
    return build_wishlist_menu(cog)


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_menu_is_a_user_menu_named_for_the_action(
    menu: app_commands.ContextMenu,
) -> None:
    assert menu.name == "View Wishlist"
    assert menu.type is AppCommandType.user


async def test_setup_registers_the_cog_and_the_menu(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], WishlistCommands)
    assert [command.name for command in bot.tree.commands] == ["View Wishlist"]


async def test_the_menu_carries_the_cogs_error_handler(
    menu: app_commands.ContextMenu,
    cog:  WishlistCommands,
) -> None:
    """
    A menu has no cog, so `cog_app_command_error` never finds it.

    Without the hand-attached handler an account refusal would reach
    the tree's last-resort handler and render `UnexpectedErrorEmbed` in
    place of the refusal the player should read.
    """
    assert menu.on_error == cog.cog_app_command_error


# ── Guards ────────────────────────────────────────────────────────────────────

async def test_the_menu_refuses_an_invoker_with_no_account(
    menu:        app_commands.ContextMenu,
    interaction: FakeInteraction,
) -> None:
    """
    The account check guards the menu as it guards the command.

    Without it the menu would be the one entry point an unregistered
    player could read wishlists from, which the owner ruled out.
    """
    with pytest.raises(NotRegisteredError):
        await menu._check_can_run(interaction)


async def test_the_menu_refuses_while_the_extension_is_disabled(
    session:  AsyncSession,
    store:    Catalog,
    user:     FakeUser,
    leveling: LevelingAPIConfig,
) -> None:
    """
    `ExtensionGate` never runs for a context menu.

    The cog mixin answers through `Cog.interaction_check`, which
    discord.py consults for a command and not for a menu, so the menu
    carries `requires_extension` instead. Without it the menu would keep
    serving wishlists after an admin switched the extension off.
    """
    switch = WishlistCogConfig(enabled=False)
    bot    = FakeBot(session, build_config(), store, leveling, switch)
    cog    = WishlistCommands(bot, switch)
    menu   = build_wishlist_menu(cog)

    interaction = FakeInteraction(bot, user)

    assert await menu._check_can_run(interaction) is False
    assert isinstance(interaction.embed, FeatureDisabledEmbed)


async def test_the_disabled_refusal_comes_before_the_interaction_defers(
    session:  AsyncSession,
    store:    Catalog,
    user:     FakeUser,
    leveling: LevelingAPIConfig,
) -> None:
    """
    `requires_extension` is the innermost decorator, so it runs first.

    Checks run in the order they were appended, and the cheapest, most
    absolute refusal should not pay for a deferral first. It also puts
    the menu's guards in the order a slash command gets them, where
    the cog's check runs ahead of `@defer`.
    """
    switch = WishlistCogConfig(enabled=False)
    bot    = FakeBot(session, build_config(), store, leveling, switch)
    cog    = WishlistCommands(bot, switch)
    menu   = build_wishlist_menu(cog)

    interaction = FakeInteraction(bot, user)

    await menu._check_can_run(interaction)

    assert interaction.response.deferred is False


async def test_the_menu_renders_the_targets_wishlist(
    menu:       app_commands.ContextMenu,
    bot:        FakeBot,
    user:       FakeUser,
    registered: int,
) -> None:
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True

    await menu.callback(interaction, user)

    assert isinstance(interaction.embed, WishlistEmbed)
