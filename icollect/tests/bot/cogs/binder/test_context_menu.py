"""
`View Cards`: the menu that opens the binder of whoever it was used on.

The first entry point into the binder that resolves somebody other
than the invoker, so what this module pins is mostly about the target:
that the view opens on *their* collection, that the control which
writes is withheld, and that a target with nothing to show — no cards,
no account, or an account that cannot be played — all read the same.

The menu reaches none of the seams a command gets for free: no cog
`interaction_check`, and no cog error handler. Both are checked through
`_check_can_run`, which is the predicate pipeline discord.py actually
runs, rather than by comparing lists of predicates.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from discord import (
    AppCommandType,
    app_commands,
)

from bot.cogs.binder.context_menu import build_binder_menu
from bot.cogs.binder.commands import BinderCommands, GRADING_COG
from bot.cogs.binder import (
    BinderCogConfig,
    setup,
)
from bot.embeds import (
    FeatureDisabledEmbed,
    BinderEmptyEmbed,
)

from database.repositories import SettingRepository
from lib.enums import Setting

from .conftest import (
    FakeInteraction,
    FakeBot,
    FakeUser,
)

if TYPE_CHECKING:
    from api.content import Catalog
    from database.models import Player
    from database.types import AsyncSession


@pytest.fixture
def menu(cog: BinderCommands) -> app_commands.ContextMenu:
    """The context menu, built from the cog as `setup` builds it."""
    return build_binder_menu(cog)


@pytest.fixture
def reader(bot: FakeBot, player: Player) -> FakeInteraction:
    """
    A deferred interaction from somebody who is not the `player`.

    The player owns every copy the fixtures persist, so this is the
    invoker for every case about reading a collection that is not the
    invoker's own.
    """
    created = FakeInteraction(bot, FakeUser(player.id + 1, name="Reader"))
    created.response.deferred = True
    return created


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_menu_is_a_user_menu_named_for_the_action(
    menu: app_commands.ContextMenu,
) -> None:
    assert menu.name == "View Cards"
    assert menu.type is AppCommandType.user


async def test_setup_registers_the_cog_and_the_menu(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], BinderCommands)
    assert [command.name for command in bot.tree.commands] == ["View Cards"]


def test_the_menu_carries_the_cogs_error_handler(
    menu: app_commands.ContextMenu,
    cog:  BinderCommands,
) -> None:
    """
    A menu has no cog, so `cog_app_command_error` never finds it.

    Without the hand-attached handler an account refusal would reach
    the tree's last-resort handler and render `UnexpectedErrorEmbed` in
    place of the refusal the player should read.
    """
    assert menu.on_error == cog.cog_app_command_error


async def test_the_menu_refuses_while_the_extension_is_disabled(
    session: AsyncSession,
    store:   Catalog,
    player:  Player,
) -> None:
    """
    `ExtensionGate` never runs for a context menu.

    The cog mixin answers through `Cog.interaction_check`, which
    discord.py consults for a command and not for a menu, so the menu
    carries `requires_extension` instead. Without it the menu would
    keep opening binders after an admin switched the extension off.
    """
    switch = BinderCogConfig(enabled=False)
    bot    = FakeBot(session, store, switch)
    menu   = build_binder_menu(BinderCommands(bot, switch))

    interaction = FakeInteraction(bot, FakeUser(player.id))

    assert await menu._check_can_run(interaction) is False
    assert isinstance(interaction.embed, FeatureDisabledEmbed)
    assert interaction.response.deferred is False


async def test_the_menu_defers_once_its_guards_pass(
    menu:        app_commands.ContextMenu,
    interaction: FakeInteraction,
) -> None:
    """
    The whole stack through the pipeline discord.py runs: the switch,
    the invoker's account, then the deferral an ephemeral screen needs.
    """
    interaction.response.deferred = False

    assert await menu._check_can_run(interaction) is True
    assert interaction.response.deferred


# ── The Target's Binder ───────────────────────────────────────────────────────

async def test_the_menu_opens_the_collection_of_the_player_it_named(
    make_copy,
    menu:   app_commands.ContextMenu,
    player: Player,
    reader: FakeInteraction,
) -> None:
    """
    The view is built over the target's ID, not the invoker's, so its
    own Refresh re-reads the collection the reader is looking at.
    """
    await make_copy("solo")

    await menu.callback(reader, FakeUser(player.id, name="Owner"))

    assert reader.view._player_id == player.id


async def test_the_menu_withholds_the_control_that_writes(
    make_copy,
    bot:    FakeBot,
    menu:   app_commands.ContextMenu,
    player: Player,
    reader: FakeInteraction,
) -> None:
    """
    Grading is the one thing in the binder that writes, and a reader
    may not send somebody else's card away. The handle is withheld
    rather than the refusal deferred to grading, so the copy page of
    another player's binder reads like one in a deployment without the
    extension.
    """
    await make_copy("solo")
    bot.cogs[GRADING_COG] = object()

    await menu.callback(reader, FakeUser(player.id, name="Owner"))

    assert reader.view._grading is None


async def test_the_invokers_own_binder_keeps_its_grading_control(
    make_copy,
    bot:         FakeBot,
    menu:        app_commands.ContextMenu,
    interaction: FakeInteraction,
) -> None:
    """
    The menu used on yourself is `/binder`, down to the handle.
    """
    await make_copy("solo")
    handle = object()
    bot.cogs[GRADING_COG] = handle

    await menu.callback(interaction, interaction.user)

    assert interaction.view._grading is handle


# ── Nothing To Show ───────────────────────────────────────────────────────────

async def test_a_target_holding_nothing_reads_as_an_empty_binder(
    menu:   app_commands.ContextMenu,
    player: Player,
    reader: FakeInteraction,
) -> None:
    """
    Named, and with no view attached. The second person wording is the
    invoker's own case, and this is not it.
    """
    await menu.callback(reader, FakeUser(player.id, name="Owner"))

    assert isinstance(reader.embed, BinderEmptyEmbed)
    assert "Owner" in reader.embed.description
    assert reader.view is None


async def test_a_target_with_no_account_reads_the_same_as_an_empty_one(
    make_copy,
    menu:   app_commands.ContextMenu,
    reader: FakeInteraction,
) -> None:
    """
    An unregistered ID, a deleted account and a ban all land here.

    `ProfileUnavailableEmbed`'s rule: nothing a player can run should
    tell them which of the three a target is in, and a collection is
    not a reason to make an exception. Reached without a collection
    read at all, since the status answers first.
    """
    await make_copy("solo")
    stranger = FakeUser(9_999_999, name="Stranger")

    await menu.callback(reader, stranger)

    assert isinstance(reader.embed, BinderEmptyEmbed)
    assert "Stranger" in reader.embed.description


async def test_a_closed_binder_reads_the_same_as_an_empty_one(
    make_copy,
    session: AsyncSession,
    menu:    app_commands.ContextMenu,
    player:  Player,
    reader:  FakeInteraction,
) -> None:
    """
    A collection the owner closed reads like one that is empty.

    The same rule the status branch above follows: what a reader is
    shown says nothing about why, so `PUBLIC_BINDER` cannot be probed
    from outside either.
    """
    await make_copy("solo")
    await SettingRepository(session).set_setting(
        player.id, Setting.PUBLIC_BINDER, False,
    )

    await menu.callback(reader, FakeUser(player.id, name="Owner"))

    assert isinstance(reader.embed, BinderEmptyEmbed)
    assert reader.view is None


async def test_a_closed_binder_still_opens_for_its_owner(
    make_copy,
    session:     AsyncSession,
    menu:        app_commands.ContextMenu,
    player:      Player,
    interaction: FakeInteraction,
) -> None:
    # The setting is about other players, and the owner is never one.
    await make_copy("solo")
    await SettingRepository(session).set_setting(
        player.id, Setting.PUBLIC_BINDER, False,
    )

    await menu.callback(interaction, FakeUser(player.id, name="Owner"))

    assert interaction.view is not None
