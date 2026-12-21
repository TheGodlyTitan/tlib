from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bot.icons import IconRegistry


__all__ = (
    "duration",
    "state",
)


def duration(seconds: float | None, /) -> str:
    """
    Render a span of seconds as the largest two units that fit.

    Parameters
    ----------
    seconds : `float` | `None`
        The span. None renders as "not ready", which is what a missing
        uptime means: the bot has not finished connecting.

    Returns
    -------
    `str`
        The rendered span, e.g. "3d 4h", "12m 06s".
    """
    if seconds is None:
        return "not ready"

    total = int(seconds)
    days, total   = divmod(total, 86_400)
    hours, total  = divmod(total, 3_600)
    minutes, secs = divmod(total, 60)

    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def state(enabled: bool, icons: IconRegistry, /) -> str:
    """
    Render an on/off state as an icon plus a word.

    Parameters
    ----------
    enabled : `bool`
        The state.
    icons : `IconRegistry`
        Resolves the icon.

    Returns
    -------
    `str`
        The rendered state.
    """
    label = "Enabled" if enabled else "Disabled"
    return f"{icons.get_toggle(enabled)} `{label}`"
