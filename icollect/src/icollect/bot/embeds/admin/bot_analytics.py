from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

from ..helpers import duration, state

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from bot.admin import BotStats


__all__ = (
    "BotAnalyticsEmbed",
)


class BotAnalyticsEmbed(Embed):
    """
    Process health: the gateway, the catalog in memory, and the pools.

    Everything here came from the live objects rather than a query, so
    this panel still renders when the database is the thing that is
    broken — which is when it is most worth reading.
    """

    def __init__(
        self,
        icons: IconRegistry,
        stats: BotStats,
    ) -> None:
        self._icons = icons
        self._stats = stats

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        stats   = self._stats
        latency = (
            "`--`  -# *no heartbeat yet*" if stats.latency_ms is None
            else f"`{stats.latency_ms:.0f}ms`"
        )
        return (
            "**```Bot Analytics```**\n"
            f"> - **Uptime:** `{duration(stats.uptime_seconds)}`\n"
            f"> - **Latency:** {latency}\n"
            f"> - **Guilds:** `{stats.guild_count}`\n"
            f"> - **Shards:** `{stats.shard_count}`\n"
            f"> - **Icons:** `{stats.icon_count:,}`\n"
            "\n"
        )

    def _build_fields(self) -> None:
        self._add_catalog()
        self._add_pools()
        self._add_icons()
        self._add_extensions()

    def _add_catalog(self) -> None:
        stats = self._stats
        size  = (
            "not measured" if stats.catalog_size_mb is None
            else f"{stats.catalog_size_mb:.1f}MB"
        )
        lines = [
            f"- **{label}:** `{count:,}`"
            for label, count in stats.catalog_counts.items()
        ]
        lines.append(f"- **Size:** `{size}`")
        lines.append(f"- **Built in:** `{stats.catalog_build_ms:.0f}ms`")

        self.add_field(
            name   = f"{self._icons.get_ui('book_image')}   Catalog",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )

    def _add_pools(self) -> None:
        pools = self._stats.pool_states

        if not pools:
            value = "> -# *No pools are configured.*"
        else:
            value = ">>> " + "\n".join(
                f"- **{pool_id}:** `{count:,}`"
                + ("  ⚠️" if count == 0 else "")
                for pool_id, count in pools.items()
            )

        self.add_field(
            name   = f"{self._icons.get_ui('package_open')}   Draw Pools",
            value  = value,
            inline = True,
        )

    def _add_icons(self) -> None:
        coverage = self._stats.icon_coverage

        if not coverage.placeholders and not coverage.missing:
            value = "> -# *Every exhaustive domain is fully covered.*"
        else:
            lines = [
                f"- **{enum_cls.__name__} placeholder:** `{len(members)}`"
                for enum_cls, members in coverage.placeholders.items()
            ] + [
                f"- **{enum_cls.__name__} missing:** `{len(members)}`  ⚠️"
                for enum_cls, members in coverage.missing.items()
            ]
            value = ">>> " + "\n".join(lines)

        self.add_field(
            name   = f"{self._icons.get_ui('image_plus')}   Icon Coverage",
            value  = value,
            inline = True,
        )

    def _add_extensions(self) -> None:
        extensions = self._stats.extensions

        if not extensions:
            value = "> -# *No extensions are loaded.*"
        else:
            value = ">>> " + "\n".join(
                f"- **{name}:** {state(enabled, self._icons)}"
                for name, enabled in extensions.items()
            )

        self.add_field(
            name   = f"{self._icons.get_ui('boxes')}   Extensions",
            value  = value,
            inline = False,
        )
