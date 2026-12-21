from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from sqlalchemy import select, func, text

from lib.enums import Currency
from database.models import Base
from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    CopyRepository,
    BanRepository,
)

from .types import (
    DatabaseStats,
    AccountStats,
    EconomyStats,
    ContentStats,
    DrawStats,
)

if TYPE_CHECKING:
    from typing import Callable
    from lib.enums import CardRarity
    from api.content import Catalog, Print
    from pools import PoolManager
    from database import AsyncSession


__all__ = (
    "GameAnalyticsService",
)


LOG = logging.getLogger(__name__)


class GameAnalyticsService:
    """
    Reads the figures the game analytics panels show.

    One method per panel, each querying only what its panel renders.
    Every "recent" figure means the last `window` entries of the draw
    log, counted by id rather than by timestamp.

    Parameters
    ----------
    catalog : `Catalog`
        The catalog projection, for resolving ids to names.
    pools : `PoolManager`
        The pool manager, for the per-pool draw tallies.
    window : `int`
        How many of the most recent draw log entries "recent" means.
        Defaults to 1000.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        catalog: Catalog,
        pools:   PoolManager,
        window:  int = 1000,
    ) -> None:
        self._session = session
        self._catalog = catalog
        self._pools   = pools
        self._window  = window

        self._players  = PlayerRepository(session)
        self._bans     = BanRepository(session)
        self._balances = BalanceRepository(session)
        self._copies   = CopyRepository(session)
        self._history  = DrawHistoryRepository(session)

    # ── Database ──────────────────────────────────────────────────────────────

    async def database_stats(self) -> DatabaseStats:
        """
        Read the database's own storage figures and row counts.

        Returns
        -------
        `DatabaseStats`
            Row counts always, and page figures only where the dialect
            answers them.
        """
        dialect = self._session.get_bind().dialect.name
        rows    = await self._row_counts()

        if dialect != "sqlite":
            return DatabaseStats(dialect=dialect, rows=rows)

        page_count = await self._pragma_int("PRAGMA page_count")
        page_size  = await self._pragma_int("PRAGMA page_size")
        size_mb    = (
            None if page_count is None or page_size is None
            else page_count * page_size / 1_048_576
        )

        return DatabaseStats(
            dialect      = dialect,
            size_mb      = size_mb,
            page_count   = page_count,
            page_size    = page_size,
            free_pages   = await self._pragma_int("PRAGMA freelist_count"),
            journal_mode = await self._pragma_text("PRAGMA journal_mode"),
            rows         = rows,
        )

    async def _pragma_int(self, statement: str, /) -> int | None:
        """Read one numeric pragma, or `None` if it did not answer."""
        value = await self._pragma_text(statement)
        return None if value is None else int(value)

    async def _pragma_text(self, statement: str, /) -> str | None:
        """Read one pragma as text, or `None` if it did not answer."""
        try:
            result = await self._session.execute(text(statement))
        except Exception:
            LOG.debug("Pragma %r is unavailable.", statement)
            return None

        value = result.scalar()
        return None if value is None else str(value)

    async def _row_counts(self) -> dict[str, int]:
        """Count rows in every mapped table, descending by count."""
        counts: dict[str, int] = {}

        for table in Base.metadata.sorted_tables:
            query  = select(func.count()).select_from(table)
            result = await self._session.execute(query)
            counts[table.name] = result.scalar_one()

        return dict(
            sorted(counts.items(), key=lambda pair: pair[1], reverse=True),
        )

    # ── Accounts ──────────────────────────────────────────────────────────────

    async def account_stats(self) -> AccountStats:
        """Count accounts in each of the three states."""
        return AccountStats(
            players = await self._players.count(),
            deleted = await self._players.count_deleted(),
            banned  = await self._bans.count_bans(),
        )

    # ── Economy ───────────────────────────────────────────────────────────────

    async def economy_stats(self) -> EconomyStats:
        """Total every currency held across every player."""
        circulation = {
            currency: await self._balances.total_balance(currency)
            for currency in Currency
        }
        return EconomyStats(circulation=circulation)

    # ── Content ───────────────────────────────────────────────────────────────

    async def content_stats(self) -> ContentStats:
        """Measure the catalog, and how much of it players hold."""
        return ContentStats(
            catalog_counts    = self._catalog_counts(),
            prints_per_series = self._prints_per_series(),
            copies            = await self._copies.count(),
            graded_copies     = await self._copies.count_graded(),
        )

    def _prints_per_series(self) -> dict[str, int]:
        """
        Count prints per series, descending, off the catalog graph.

        Every series is included, one with no prints at zero.
        """
        series = self._catalog.series.values()
        tally  = {entry.name: len(entry.prints) for entry in series}

        return dict(
            sorted(tally.items(), key=lambda pair: pair[1], reverse=True),
        )

    # ── Draws ─────────────────────────────────────────────────────────────────

    async def draw_stats(self) -> DrawStats:
        """Aggregate the draw log, whole and windowed."""
        latest = await self._history.latest_id()
        since  = max(latest - self._window, 0)

        cards  = await self._history.count_by_card_ids(since=since)
        prints = await self._history.count_by_print_ids(since=since)

        return DrawStats(
            total          = await self._history.count(),
            recent         = await self._history.count_since(since),
            window         = min(self._window, latest),
            drawers        = await self._history.count_drawers(),
            recent_drawers = await self._history.count_drawers(since=since),
            pity_draws     = await self._history.count_pity(since=since),
            draws_per_pool = await self._draws_per_pool(),
            top_rarities   = self._rarity_tally(cards),
            top_prints     = self._named_prints(prints, limit=10),
            top_expansions = self._fold_prints(
                prints, lambda entry: entry.expansion.name, limit=10,
            ),
            top_series     = self._fold_prints(
                prints, lambda entry: entry.series.name, limit=10,
            ),
        )

    async def _draws_per_pool(self) -> dict[str, int]:
        """All-time draws per configured pool."""
        return {
            pool_id: await self._history.count_by_pool(pool_id)
            for pool_id in self._pools.pool_ids
        }

    # ── Catalog Resolution ────────────────────────────────────────────────────
    #
    # Draw counts come back keyed on card or print id. Rarities, names and
    # parentage are resolved against the in-memory catalog rather than
    # joined in SQL: the catalog already holds every print and its whole
    # graph, so the join would buy nothing and cost a query per render.

    def _rarity_tally(
        self,
        cards: list[tuple[str, int]],
    ) -> dict[CardRarity, int]:
        """
        Fold per-card draw counts into per-rarity counts, descending.

        A card id the catalog has no entry for is skipped.
        """
        tally: dict[CardRarity, int] = {}

        for card_id, draws in cards:
            card = self._catalog.card(card_id)
            if card is None:
                continue
            tally[card.rarity] = tally.get(card.rarity, 0) + draws

        return dict(
            sorted(tally.items(), key=lambda pair: pair[1], reverse=True),
        )

    def _named_prints(
        self,
        prints: list[tuple[str, int]],
        *,
        limit: int,
    ) -> list[tuple[str, int]]:
        """
        Resolve the most-drawn print ids to names, keeping the order.

        A print the catalog no longer holds falls back to its id.
        """
        named: list[tuple[str, int]] = []

        for print_id, draws in prints:
            if len(named) == limit:
                break
            entry = self._catalog.print(print_id)
            named.append((entry.name if entry else print_id, draws))

        return named

    def _fold_prints(
        self,
        prints: list[tuple[str, int]],
        name:   Callable[[Print], str],
        *,
        limit:  int,
    ) -> list[tuple[str, int]]:
        """
        Fold per-print draw counts up to one of a print's ancestors.

        Parameters
        ----------
        prints : `list[tuple[str, int]]`
            `(print_id, draws)` pairs, in any order.
        name : `Callable[[Print], str]`
            Reads the ancestor's display name off a print.
        limit : `int`
            How many of the heaviest ancestors to return.

        Returns
        -------
        `list[tuple[str, int]]`
            `(name, draws)` pairs, descending by draws. A print the
            catalog no longer holds contributes to nothing.
        """
        tally: dict[str, int] = {}

        for print_id, draws in prints:
            entry = self._catalog.print(print_id)
            if entry is None:
                continue
            key = name(entry)
            tally[key] = tally.get(key, 0) + draws

        ordered = sorted(tally.items(), key=lambda pair: pair[1], reverse=True)
        return ordered[:limit]
