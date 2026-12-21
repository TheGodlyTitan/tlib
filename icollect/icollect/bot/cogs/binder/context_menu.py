from __future__ import annotations
from typing import TYPE_CHECKING

from discord import app_commands

if TYPE_CHECKING:
    from .commands import BinderCommands


__all__ = (
    "MENU_NAME",
    "build_binder_menu",
)


MENU_NAME = "View Cards"
"""The label Discord shows in a user's Apps submenu."""


def build_binder_menu(cog: BinderCommands) -> app_commands.ContextMenu:
    """
    Build the user context menu that opens a player's binder.

    The menu is not a cog member and discord.py does not collect one
    from a cog body, so it is constructed here and added to the tree by
    `setup`. Two seams every command in the project relies on do not
    reach it, and both are closed by hand:

    The checks come from the callback. `ContextMenu.__init__` reads
    `__discord_app_commands_checks__` off whatever it is handed, so the
    decorators on `BinderCommands.view_cards` are the menu's guards.
    `Cog.interaction_check`, and with it `ExtensionGate`, never runs
    for a menu, which is why that callback carries
    `requires_extension`.

    The error handler is attached. `cog_app_command_error` is a cog
    method and the menu has no cog, so its errors would otherwise reach
    the bot's last-resort handler and render `UnexpectedErrorEmbed` in
    place of an account refusal. Setting `on_error` also matters for a
    second reason: `CommandTree._call` invokes the menu's handler and
    then the tree's unconditionally, with no early return between them,
    so `ICollectTree.on_error`'s `_has_any_error_handlers` guard is what
    stops one interaction getting two replies.

    This is `wishlist/context_menu.py` with the names changed. The
    three are kept separate rather than shared because each version is
    bound to its own cog type and its own checks.

    Parameters
    ----------
    cog : `BinderCommands`
        The cog supplying the callback and the error handler.

    Returns
    -------
    `app_commands.ContextMenu`
        The menu, ready for `bot.tree.add_command`.
    """
    menu = app_commands.ContextMenu(
        name     = MENU_NAME,
        callback = cog.view_cards,
    )
    menu.error(cog.cog_app_command_error)
    return menu
