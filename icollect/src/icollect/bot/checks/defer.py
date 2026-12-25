from __future__ import annotations
from typing import TYPE_CHECKING

from discord import app_commands

if TYPE_CHECKING:
    from discord import Interaction


__all__ = (
    "defer",
)


# ── Checks ────────────────────────────────────────────────────────────────────

def defer(*, ephemeral: bool = True):
    """
    App command check that defers the interaction response before the
    command body runs.

    Place this as the innermost decorator (closest to the function)
    so every subsequent check and the command body can safely assume
    the interaction is already deferred, and every response can use
    `followup.send(...)`.

    Parameters
    ----------
    ephemeral : `bool`
        Whether the deferred response should be ephemeral. Defaults
        to True.

    Usage
    -----
    ```python
        @app_commands.command(...)
        @is_registered()
        @defer(ephemeral=True)
        async def my_command(self, interaction: Interaction) -> None:
            ...
    ```
    """
    async def predicate(interaction: Interaction) -> bool:
        await interaction.response.defer(ephemeral=ephemeral)
        return True

    return app_commands.check(predicate)
