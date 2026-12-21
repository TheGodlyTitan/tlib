from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from .embeds import FeatureDisabledEmbed
from .utils import respond

if TYPE_CHECKING:
    from discord import Interaction
    from pydantic import BaseModel
    from config import ICollectConfig


__all__ = (
    "ExtensionGate",
    "extension_name",
    "extension_enabled",
    "set_extension_enabled",
    "toggleable_extensions",
)


LOG = logging.getLogger(__name__)


# ── Resolution ────────────────────────────────────────────────────────────────

def extension_name(module: str, /) -> str:
    """
    Resolve an extension's name from a module path inside it.

    `"bot.cogs.draw.commands"` → `"draw"`. The name is the key the
    extension's config sits under on `DiscordConfig`, which is what
    makes a cog able to find its own switch without being told where
    it lives.

    Parameters
    ----------
    module : `str`
        A dotted module path, normally `type(cog).__module__`.

    Returns
    -------
    `str`
        The extension name.
    """
    parts = module.split(".")
    try:
        idx = parts.index("cogs")
    except ValueError:
        idx = 0
    return parts[idx + 1] if idx + 1 < len(parts) else parts[idx]


def extension_enabled(config: ICollectConfig, name: str, /) -> bool:
    """
    Whether an extension is currently enabled.

    An extension with no config section, or a section with no `enabled`
    field, is always enabled — absence of a switch is not a disabled
    switch.

    Parameters
    ----------
    config : `ICollectConfig`
        The live config.
    name : `str`
        The extension name, as `extension_name` resolves it.

    Returns
    -------
    `bool`
        True unless the extension has an `enabled` flag that is False.
    """
    section = _switched_section(config, name)
    return True if section is None else bool(section.enabled)


def toggleable_extensions(config: ICollectConfig, /) -> dict[str, bool]:
    """
    Every extension that has an `enabled` switch, and its current state.

    Discovered from the config object rather than kept in a list, so a
    new extension with an `enabled` field appears in the admin controls
    without anything being registered.

    Parameters
    ----------
    config : `ICollectConfig`
        The live config.

    Returns
    -------
    `dict[str, bool]`
        Extension name to enabled state, in field order.
    """
    return {
        name: bool(section.enabled)
        for name, section in _sections(config)
    }


def set_extension_enabled(
    config: ICollectConfig,
    name:   str,
    state:  bool,
) -> bool:
    """
    Flip an extension's switch on the live config.

    In-memory only, and deliberately so: the extension stays loaded and
    its commands stay in Discord's tree, so a toggle takes effect on the
    next invocation with no re-sync — and a restart returns to whatever
    the extension's config file says, which is what an operator can
    actually review.

    Parameters
    ----------
    config : `ICollectConfig`
        The live config.
    name : `str`
        The extension to toggle.
    state : `bool`
        The state to set.

    Returns
    -------
    `bool`
        True if the switch was set, False if that extension has none.
    """
    section = _switched_section(config, name)
    if section is None:
        return False

    section.enabled = state
    LOG.warning(
        "Extension %r %s at runtime.",
        name,
        "enabled" if state else "disabled",
    )
    return True


def _sections(config: ICollectConfig):
    """
    Yield `(name, section)` for every config section with an `enabled`.

    One namespace, because whether this client offers a command is a
    decision about this client rather than a rule a second client
    would honour, so every switch sits on `discord`.
    """
    discord = config.discord

    for name in type(discord).model_fields:
        section = getattr(discord, name, None)
        if _is_switched(section):
            yield name, section


def _is_switched(section: BaseModel | None, /) -> bool:
    """Whether a config section carries a boolean `enabled` field."""
    return isinstance(getattr(section, "enabled", None), bool)


def _switched_section(config: ICollectConfig, name: str, /):
    """
    The switched section for one extension, or None if it has none.

    Looked up by name rather than by walking `_sections`, so a lookup
    does not depend on `DiscordConfig` declaring the field: a section
    that is absent, None, or carries no `enabled` all answer the same
    "no switch here".
    """
    section = getattr(config.discord, name, None)
    return section if _is_switched(section) else None


# ── Gate ──────────────────────────────────────────────────────────────────────

class ExtensionGate:
    """
    Mixin refusing every command in a cog while its extension is off.

    Mix in ahead of `commands.Cog` / `commands.GroupCog`, which is what
    puts this `interaction_check` in front of the cog's commands:

    ```python
    class DrawCommands(ExtensionGate, commands.GroupCog, group_name="draw"):
        ...
    ```

    Why one gate instead of per-cog checks
    -------------------------------------
    Every extension previously answered "am I enabled" its own way —
    draw matched a `DrawFeatureDisabled` error to an embed, admin raised
    from its own `interaction_check`, catalog never asked — so an admin
    toggle would have taken effect in some extensions and not others.
    One check reached by every command is the only version where the
    switch means the same thing everywhere.

    Why it answers instead of raising
    ---------------------------------
    Raising would hand the refusal to whichever error handler the cog
    happens to have, and a cog that returns None for errors it doesn't
    recognise would swallow it. Answering here and returning False keeps
    the message independent of that: discord.py then raises a plain
    `CheckFailure` which no handler needs to recognise, because the user
    has already been told.

    A cog that needs its own `interaction_check` as well must call
    `await super().interaction_check(interaction)` and respect a False.
    """

    async def interaction_check(self, interaction: Interaction) -> bool:
        """
        Refuse the command if this cog's extension is disabled.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction being checked.

        Returns
        -------
        `bool`
            True to let the command run.
        """
        name = extension_name(type(self).__module__)

        if extension_enabled(interaction.client.app_config, name):
            return True

        LOG.debug(
            "Refused '%s' for %s (%s) — extension %r is disabled.",
            getattr(interaction.command, "qualified_name", "unknown"),
            interaction.user.name,
            interaction.user.id,
            name,
        )
        await respond(
            interaction,
            embed = FeatureDisabledEmbed(interaction.client.icons, name.title()),
        )
        return False
