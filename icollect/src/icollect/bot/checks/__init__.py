"""
Checks
~~~~~~
Every app command check the cogs run, in one place.

A check here is a shared gate rather than one cog's property: it reads
an interaction, raises an `icollect.bot.errors` refusal or answers the
interaction itself, and knows nothing about who called it. That is
what lets `is_admin` live beside `is_registered` even though one cog
uses it — the check is not admin code, it is a client gate that reads
a config list.

Four questions, and `defer`:

- `accounts` — may this player act at all.
- `leveling` — has this player unlocked what they are asking for.
- `features` — is the asking extension switched on.
- `admin`    — is the caller one of the configured admin IDs.
- `cooldown` — may this player draw yet.
- `defer`    — not a gate at all, but an app command check by
               mechanism, so it lives with the rest.

`cooldown` keeps the draw buckets as well as the check over them,
because `dynamic_cooldown` closes over the mapping it builds and the
rate comes from a config the admin panel can edit while the bot runs.

Each is a client concern the whole way down. The service layer's half
of the same questions is `AccountService.resolve_status` and
`LevelingService`'s unlock curve, neither of which knows what a check is.
"""
from .accounts import (
    resolve_status,
    status_error,
    is_registered,
    has_status,
)
from .leveling import (
    check_unlock,
    requires_unlock,
)
from .features import requires_extension
from .admin    import is_admin
from .defer    import defer
from .cooldown import draw_cooldown


__all__ = (
    "resolve_status",
    "status_error",
    "is_registered",
    "has_status",
    "check_unlock",
    "requires_unlock",
    "requires_extension",
    "is_admin",
    "defer",
    "draw_cooldown",
)
