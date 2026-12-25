from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from lib.enums import (
    ContentScope,
    PrintTier,
)

from .errors import (
    DrawPoolInconsistencyError,
    DrawPoolUnavailable,
)
from .types import RollOutcome

if TYPE_CHECKING:
    from random import Random
    from lib.types import (
        PlayerID,
        PrintID,
        CardID,
    )
    from api.content import (
        Catalog,
        Print,
    )
    from pools import (
        PoolManager,
        PrintPool,
    )
    from database.repositories import (
        DrawHistoryRepository,
        PityRepository,
    )
    from database.models import DrawHistory
    from .rules import (
        RecencyConfig,
        PityConfig,
    )
    from .buffer import DrawBuffer
    from .types import DrawEntry


__all__ = (
    "DrawRoller",
)


LOG = logging.getLogger(__name__)


class DrawRoller:
    """
    Chooses which print a draw produces.

    Which pool to roll (pity or standard), which prints the recency
    windows forbid, and how many rerolls to spend avoiding them. Hands
    back a `RollOutcome` and writes nothing.

    Recency windows read `DrawBuffer` ahead of `draw_history`, so a
    window spanning a flush boundary still means the last n draws, and
    they are advisory: a roll that keeps landing on a recent print is
    accepted after `recency.max_attempts` and marked `exhausted`.
    """

    def __init__(
        self,
        *,
        catalog:    Catalog,
        pools:      PoolManager,
        history:    DrawHistoryRepository,
        buffer:     DrawBuffer,
        pity:       PityRepository,
        pool_id:    str,
        pity_rules: PityConfig,
        recency:    RecencyConfig,
        rng:        Random | None = None,
    ) -> None:
        self._catalog    = catalog
        self._pools      = pools
        self._history    = history
        self._buffer     = buffer
        self._pity       = pity
        self._pool_id    = pool_id
        self._pity_rules = pity_rules
        self._recency    = recency
        self._rng        = rng

    # ── Rolling ───────────────────────────────────────────────────────────────

    async def roll(self, player_id: PlayerID, /) -> RollOutcome:
        """
        Roll a print for a player, honouring pity and recency.

        Returns
        -------
        `RollOutcome`
            The selected print, its odds, and how it was reached.

        Raises
        ------
        `DrawPoolUnavailable`
            If the resolved pool has nothing drawable and neither does the
            standard pool.
        `DrawPoolInconsistencyError`
            If a rolled print id is absent from the catalog.
        """
        pool, was_pity = await self._select_pool(player_id)
        excluded       = await self._exclusions(player_id)

        print_id, odds, attempts, exhausted = self._roll_avoiding(pool, excluded)

        return RollOutcome(
            print     = self._resolve(print_id),
            odds      = odds,
            pool_id   = pool.id,
            tier      = PrintTier.of(odds, pool.print_count),
            was_pity  = was_pity,
            attempts  = attempts,
            exhausted = exhausted,
        )

    async def roll_specific(self, print_id: PrintID, /) -> RollOutcome:
        """
        Build a roll outcome for a known print, bypassing selection.

        The odds reported are the print's real odds in the standard pool,
        or 0.0 if that pool does not hold it.

        Returns
        -------
        `RollOutcome`
            The outcome, with `attempts` at 0 to mark that nothing was
            rolled.

        Raises
        ------
        `DrawPoolInconsistencyError`
            If `print_id` is absent from the catalog.
        """
        pool = self._pools.get_pool(self._pool_id)
        odds = pool.odds_of(print_id)

        return RollOutcome(
            print    = self._resolve(print_id),
            odds     = odds,
            pool_id  = pool.id,
            tier     = PrintTier.of(odds, pool.print_count),
            attempts = 0,
        )

    def _roll_avoiding(
        self,
        pool:     PrintPool,
        excluded: tuple[set[PrintID], set[CardID]],
    ) -> tuple[PrintID, float, int, bool]:
        """
        Roll until a print clears the exclusions, or the budget runs out.

        Parameters
        ----------
        excluded : `tuple[set[PrintID], set[CardID]]`
            Print ids and card ids the recency windows forbid, in that
            order.

        Returns
        -------
        `tuple[PrintID, float, int, bool]`
            The chosen print id, its odds, how many rolls it took, and
            whether the budget was exhausted. An exhausted budget still
            returns the last roll.
        """
        print_excluded, card_excluded = excluded

        if not print_excluded and not card_excluded:
            print_id, odds = pool.roll(self._rng)
            return print_id, odds, 1, False

        budget = self._recency.max_attempts

        for attempt in range(1, budget + 1):
            print_id, odds = pool.roll(self._rng)

            if print_id in print_excluded:
                continue
            if self._resolve(print_id).card_id in card_excluded:
                continue

            return print_id, odds, attempt, False

        # Every attempt was a recent repeat. `print_id` and `odds` hold the
        # last roll, which is the one being accepted — the alternative is
        # refusing a draw the player is entitled to.
        LOG.debug(
            "Recency exhausted %d attempt(s) against pool %r — accepting a "
            "repeat. Pool holds %d drawable print(s) against %d/%d excluded.",
            budget,
            pool.id,
            pool.print_count,
            len(print_excluded),
            len(card_excluded),
        )
        return print_id, odds, budget, True

    # ── Pool Selection ────────────────────────────────────────────────────────

    async def _select_pool(
        self,
        player_id: PlayerID,
    ) -> tuple[PrintPool, bool]:
        """
        Choose the pool this draw rolls against.

        Returns
        -------
        `tuple[PrintPool, bool]`
            The pool, and whether pity selected it. A missing or empty
            pity pool falls back to the standard pool.

        Raises
        ------
        `DrawPoolUnavailable`
            If neither the resolved pool nor the standard pool is
            drawable.
        """
        pool_id, was_pity = await self._resolve_pool_id(player_id)
        pool = self._pool_or_none(pool_id)

        if pool is not None and not pool.is_empty:
            return pool, was_pity

        # A pity pool that is missing or empty is a configuration problem,
        # not a reason to deny the draw — fall back to the standard pool
        # and say so loudly enough to be fixed.
        if was_pity:
            LOG.warning(
                "Pity pool %r is %s — falling back to the standard pool.",
                pool_id,
                "absent" if pool is None else "empty",
            )
            fallback = self._pool_or_none(self._pool_id)
            if fallback is not None and not fallback.is_empty:
                return fallback, False

        raise DrawPoolUnavailable(pool_id)

    async def _resolve_pool_id(
        self,
        player_id: PlayerID,
    ) -> tuple[str, bool]:
        """
        Return the pool id to roll, and whether the player's pity streak
        selected it.
        """
        pity = self._pity_rules

        if not pity.enabled:
            return self._pool_id, False

        count = await self._pity.get_pity(player_id)
        if count >= pity.threshold:
            LOG.debug(
                "Pity triggered for player %s (count=%d >= threshold=%d).",
                player_id,
                count,
                pity.threshold,
            )
            return pity.pool_id, True

        return self._pool_id, False

    def _pool_or_none(self, pool_id: str) -> PrintPool | None:
        """
        Look a pool up without raising for an unknown id.

        Returns
        -------
        `PrintPool` | `None`
            The pool, or `None` if the manager does not hold it.
        """
        if pool_id not in self._pools:
            return None
        return self._pools.get_pool(pool_id)

    # ── Recency ───────────────────────────────────────────────────────────────

    async def _exclusions(
        self,
        player_id: PlayerID,
    ) -> tuple[set[PrintID], set[CardID]]:
        """
        Gather what the recency windows currently forbid.

        A print-scoped window blocks the exact variant, a card-scoped one
        blocks every variant of it, so the two are kept apart.

        Returns
        -------
        `tuple[set[PrintID], set[CardID]]`
            Excluded print ids and excluded card ids. Both empty when
            recency is off.
        """
        recency = self._recency

        prints: set[PrintID] = set()
        cards:  set[CardID]  = set()

        if not recency.enabled:
            return prints, cards

        windows = (
            (recency.player, {"player_id": player_id, "limit": recency.player.window}),
            (recency.global_, {"limit": recency.global_.window}),
        )

        for window, query in windows:
            if not window.enabled:
                continue

            recent = await self._recent(**query)

            if window.scope is ContentScope.PRINT:
                prints.update(entry.print_id for entry in recent)
            else:
                cards.update(entry.card_id for entry in recent)

        LOG.debug(
            "Recency exclusions for player %s: %d print(s), %d card(s).",
            player_id,
            len(prints),
            len(cards),
        )
        return prints, cards

    async def _recent(
        self,
        *,
        limit:     int,
        player_id: PlayerID | None = None,
    ) -> list[DrawEntry | DrawHistory]:
        """
        Return the last `limit` draws, newest first.

        Buffered entries come first and the log supplies the remainder.
        The two row types share only `print_id` and `card_id`, which is
        all a recency window reads.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one player. `None` spans every player.

        Returns
        -------
        `list[DrawEntry | DrawHistory]`
            The draws, newest first, or an empty list.
        """
        buffered = self._buffer.entries(player_id=player_id)
        recent: list[DrawEntry | DrawHistory] = list(
            reversed(buffered[-limit:]),
        )

        if len(recent) >= limit:
            return recent

        written = await self._history.get_history(
            player_id = player_id,
            limit     = limit - len(recent),
        )
        return recent + written

    # ── Resolution ────────────────────────────────────────────────────────────

    def _resolve(self, print_id: PrintID) -> Print:
        """
        Resolve a print id against the catalog.

        Returns
        -------
        `Print`
            The print the id names.

        Raises
        ------
        `DrawPoolInconsistencyError`
            If the catalog does not hold it, meaning pool and catalog
            were rebuilt out of step.
        """
        print_ = self._catalog.print(print_id)
        if print_ is None:
            raise DrawPoolInconsistencyError(print_id)
        return print_
