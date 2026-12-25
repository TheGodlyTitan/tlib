from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from api.analytics import (
    DatabaseStats,
    AccountStats,
    EconomyStats,
    ContentStats,
    DrawStats,
)

if TYPE_CHECKING:
    from datetime import datetime
    from discord import File
    from bot.icons import IconCoverage


__all__ = (
    "AnalyticsSnapshot",
    "OperationResult",
    "CommandStats",
    "BotStats",
)


@dataclass(frozen=True, slots=True)
class BotStats:
    """
    A snapshot of the running process, taken at one instant.

    Everything here is read from the live bot, catalog and pool manager.
    Nothing is queried and nothing is stored, so building this is a
    handful of attribute reads however large the catalog is.

    Attributes
    ----------
    guild_count : `int`
        Guilds the bot is currently in.
    shard_count : `int`
        Shards the client is running, or 1 when unsharded.
    latency_ms : `float` | `None`
        Websocket heartbeat latency. None before the first heartbeat,
        when discord.py reports NaN.
    uptime_seconds : `float` | `None`
        Seconds since the bot became ready. None if it hasn't yet.
    extensions : `dict[str, bool]`
        Loaded extension name to whether it is currently enabled.
    catalog_size_mb : `float` | `None`
        Measured size of the live catalog. None if measurement is off.
    catalog_build_ms : `float`
        How long the current catalog took to assemble.
    catalog_counts : `dict[str, int]`
        Series/expansion/set/card/print totals in the live catalog.
    pool_states : `dict[str, int]`
        Pool id to the number of drawable prints it holds.
    icon_count : `int`
        Icons in the registry.
    icon_coverage : `IconCoverage`
        Case A (placeholder) and Case B (missing) icons, per enum domain,
        from the last icon load or reload.
    """

    guild_count:    int
    shard_count:    int
    latency_ms:     float | None
    uptime_seconds: float | None
    extensions:     dict[str, bool]
    catalog_size_mb:  float | None
    catalog_build_ms: float
    catalog_counts:   dict[str, int]
    pool_states:      dict[str, int]
    icon_count:       int
    icon_coverage:    IconCoverage

    @property
    def empty_pools(self) -> tuple[str, ...]:
        """
        Pools holding nothing drawable.

        The one thing on this snapshot that means the bot is broken
        rather than merely busy, so it is named rather than left for a
        reader to spot in the list.
        """
        return tuple(
            pool_id for pool_id, count in self.pool_states.items() if count == 0
        )


@dataclass(frozen=True, slots=True)
class CommandStats:
    """
    Which application commands have run on this process.

    Counted in memory by `BotClient.on_app_command_completion`, so the
    figures cover the current process and nothing before it. There is no
    table behind them, which is why `since` is on the snapshot: a usage
    count with no start is unreadable.

    Attributes
    ----------
    uses : `dict[str, int]`
        Qualified command name to completed invocations, descending.
    total : `int`
        Every completed invocation counted.
    since : `datetime` | `None`
        When the counting started, which is when the bot became ready.
        None if it has not yet.
    """

    uses:  dict[str, int]
    total: int
    since: datetime | None = None


# One scope renders one snapshot, and the six span both halves of the
# split: five come from `GameAnalyticsService` and `CommandStats` from
# `ProcessStats`. The union therefore lives with the view that picks
# between them, not in either half.
type AnalyticsSnapshot = (
    CommandStats
    | DatabaseStats
    | AccountStats
    | EconomyStats
    | ContentStats
    | DrawStats
)
"""Whichever of the six snapshots one analytics scope is rendered from."""


@dataclass(frozen=True, slots=True)
class OperationResult:
    """
    What one operational task did.

    Attributes
    ----------
    ok : `bool`
        Whether the task completed.
    title : `str`
        The task's name, for the result heading.
    lines : `list[str]`
        Result lines, already formatted for display.
    files : `list[File]`
        Attachments the task produced. Built by the service rather than
        named as paths for the view to open: a pool report is rendered in
        memory and never touches disk, so there is no path to hand over.
    elapsed_ms : `float`
        How long it took.
    """

    ok:         bool
    title:      str
    lines:      list[str]  = field(default_factory=list)
    files:      list[File] = field(default_factory=list)
    elapsed_ms: float      = 0.0
