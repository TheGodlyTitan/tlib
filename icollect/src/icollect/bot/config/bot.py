from __future__ import annotations
from pydantic import BaseModel

from .commands import CommandsConfig
from .extensions import ExtensionLoaderConfig
from .icons import IconsConfig


class BotConfig(BaseModel):
    """
    Discord client settings.

    Attributes
    ----------
    token : `str`
        The bot's Discord authentication token. Populated by
        `ICollectConfig.from_yaml` from the ICOLLECT_DISCORD_TOKEN
        variable — never present in bot.yml itself.
    owner_ids : `list[int]`
        Discord user IDs permitted to run admin-only commands.
    commands : `CommandsConfig`
        Slash command sync behavior.
    extensions : `ExtensionLoaderConfig`
        Config for extensions loading
    icons : `IconsConfig`
        Icon registry data directory and fallback emoji.
    """

    # ── Core Config ───────────────────────────────────────────────────────────

    token:      str
    owner_ids:  list[int]
    commands:   CommandsConfig
    extensions: ExtensionLoaderConfig
    icons:      IconsConfig
    
