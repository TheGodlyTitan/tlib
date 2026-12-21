"""
The command tree's error forwarding.

`BotClient.on_app_command_error` reads like a discord.py event, but the
library has no such event — nothing dispatched it, so the bot's
last-resort handler and its `UnexpectedErrorEmbed` were unreachable.
`ICollectTree.on_error` is what connects them, and the branch worth
pinning is the one that stops a cog's own handler being talked over.

Called unbound against a duck-typed `self`: constructing a real
`CommandTree` needs a connected client, and the method under test only
ever touches `self.client`.
"""
from __future__ import annotations

import pytest
from discord.app_commands import AppCommandError

from bot.tree import ICollectTree


class Client:
    def __init__(self) -> None:
        self.forwarded: list[AppCommandError] = []

    async def on_app_command_error(self, interaction, error) -> None:
        self.forwarded.append(error)


class Tree:
    """Stands in for the tree instance — `on_error` reads only `client`."""

    def __init__(self) -> None:
        self.client = Client()


class Command:
    def __init__(self, *, handled: bool) -> None:
        self._handled = handled

    def _has_any_error_handlers(self) -> bool:
        return self._handled


class Interaction:
    def __init__(self, command) -> None:
        self.command = command


@pytest.mark.asyncio
async def test_an_unhandled_error_reaches_the_client() -> None:
    tree  = Tree()
    error = AppCommandError("boom")

    await ICollectTree.on_error(tree, Interaction(Command(handled=False)), error)

    assert tree.client.forwarded == [error]


@pytest.mark.asyncio
async def test_a_cogs_own_handler_is_not_talked_over() -> None:
    """
    `_dispatch_error` calls the cog's handler and then this, so a command
    whose cog already answered must not be answered again — two messages
    on one interaction.
    """
    tree = Tree()

    await ICollectTree.on_error(
        tree, Interaction(Command(handled=True)), AppCommandError("boom")
    )

    assert tree.client.forwarded == []


@pytest.mark.asyncio
async def test_an_error_with_no_command_still_reaches_the_client() -> None:
    """
    A failure before the command resolved — there is no cog to have
    handled it, so the bot-level handler is the only thing that can
    answer.
    """
    tree  = Tree()
    error = AppCommandError("boom")

    await ICollectTree.on_error(tree, Interaction(None), error)

    assert tree.client.forwarded == [error]
