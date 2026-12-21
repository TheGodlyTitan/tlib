from __future__ import annotations

from pydantic import (
    field_validator,
    BaseModel, 
    Field, 
)
from utils.pydantic import validate_snowflake


class CommandsConfig(BaseModel):
    """
    Slash command sync and registration configuration.

    Attributes
    ----------
    clear_stale : bool
        If True, clears existing global commands before syncing —
        prevents duplicate registrations left over from a previous
        run with different sync settings (e.g. guild and global sync
        both having been enabled at some point).
    guild_ids : list[int]
        If non-empty, commands sync to these guilds only, for
        near-instant propagation during development.
    global_sync : bool
        Whether to also sync commands globally.
    """
    
    # ── Attributes ────────────────────────────────────────────────────────────
    
    clear_stale: bool = False
    guild_ids:   list[int] = Field(default_factory=list)
    global_sync: bool = True

    # ── Validation ────────────────────────────────────────────────────────────
    
    @field_validator("guild_ids")
    @classmethod
    def validate_guild_ids(cls, value: list[int]) -> list[int]:
        """
        Ensure every guild id is a valid Discord snowflake.

        Parameters
        ----------
        value : list[int]
            The raw list of guild ids.

        Returns
        -------
        list[int]
            The value, unchanged, once validated.

        Raises
        ------
        ValueError
            If any entry isn't a valid snowflake.
        """
        for guild_id in value:
            validate_snowflake(guild_id)
        return value