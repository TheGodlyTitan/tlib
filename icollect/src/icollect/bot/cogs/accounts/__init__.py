"""
Accounts
~~~~~~~~
The Discord half of accounts: `/start`, `/restore` and the deletion
confirmation. The retention sweep is `icollect.api.maintenance`'s —
it honours a deadline the bot promised a player, and should not need
a gateway connection to do it. The embeds that word a refusal
are `icollect.bot.embeds`, where every cog's are, and so is the
resolver that picks between them. The checks every other feature gates
on are `icollect.bot.checks`: a gate seven cogs run is the client's,
not one feature's.

The lifecycle itself is not here. `AccountService`, `AccountStatus`,
`StatusCache` and the account errors live in `icollect.api.accounts`, which
five other extensions import directly rather than reaching through this
package. That split is the reason importing one of their services no
longer drags a cog, the embeds and the icon registry in behind it.

What this package exports
-------------------------
`AccountsCogConfig` and `setup`, and nothing else. Nothing in another cog
imports anything from here: a gate comes from `bot.checks` and the
embed for a refused account comes from `bot.embeds`.

```python
from bot.checks import is_registered
from bot.handler import handle_command_error
```
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import AccountsCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "3.0.0"
__all__ = (
    "AccountsCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register this extension's cogs with the bot.

    Takes the status cache `icollect.api.accounts` shares rather than
    building it: `iCollectAPI` configures it at construction, so the
    checks seven other features run are already live whether or not
    this extension loads at all.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register cogs against.
    """
    from api.accounts import status_cache

    from .commands import AccountCommands

    config = bot.app_config.discord.accounts
    rules  = bot.app_config.api.accounts
    cache  = status_cache()

    await bot.add_cog(AccountCommands(bot, config, rules, cache))
