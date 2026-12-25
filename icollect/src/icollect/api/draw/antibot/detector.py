from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from collections import deque
from statistics import fmean, pstdev
import logging
import time

if TYPE_CHECKING:
    from lib.types import PlayerID
    from ..rules import (
        HeuristicsConfig,
        AntiBotConfig,
    )


__all__ = (
    "Suspicion",
    "DrawTiming",
    "BotDetector",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Suspicion:
    """
    One player's automation score, and what produced it.

    The breakdown is kept because the score alone is not actionable: 0.8
    from volume means a player draws a lot, 0.8 from regularity means
    their gaps have no human variance.

    Attributes
    ----------
    score : `float`
        Weighted total, 0.0–1.0.
    regularity : `float`
        How metronomic the recent intervals are, 0.0–1.0.
    promptness : `float`
        How tightly draws hug the cooldown floor, 0.0–1.0.
    volume : `float`
        Sustained draw rate against the configured ceiling, 0.0–1.0.
    samples : `int`
        Intervals the score was computed from.
    """

    score:      float
    regularity: float
    promptness: float
    volume:     float
    samples:    int

    @property
    def is_scored(self) -> bool:
        """Whether there were enough samples to produce a real score."""
        return self.samples > 0

    def __str__(self) -> str:
        return (
            f"score={self.score:.2f} "
            f"(regularity={self.regularity:.2f} "
            f"promptness={self.promptness:.2f} "
            f"volume={self.volume:.2f}) "
            f"samples={self.samples}"
        )


@dataclass(slots=True)
class DrawTiming:
    """
    A player's recent draw cadence.

    Attributes
    ----------
    intervals : `deque[float]`
        Seconds between consecutive draws, oldest first. Bounded by the
        configured `sample_size`.
    last_at : `float` | `None`
        Monotonic time of the most recent draw, or `None` for a player
        who has not drawn since the process started.
    since_challenge : `int`
        Draws since this player last passed a challenge. Counts up from
        zero and gates the grace period.
    """

    intervals:       deque[float]
    last_at:         float | None = None
    since_challenge: int = 0

    @classmethod
    def sized(cls, sample_size: int) -> DrawTiming:
        """
        Build an empty record holding at most `sample_size` intervals.
        """
        return cls(intervals=deque(maxlen=sample_size))


class BotDetector:
    """
    Scores how automated a player's draw cadence looks.

    Timing only: nothing here reads who the player is, what they own, or
    what they have earned. Three signals are weighted together —
    regularity of the intervals, promptness against the cooldown floor,
    and sustained volume — and none is thresholded alone.

    Timing is process-local and starts empty on boot, so a restart
    forgives everyone until `min_samples` draws have accumulated again.
    """

    def __init__(self, config: AntiBotConfig, *, cooldown: float = 0.0) -> None:
        self._config   = config
        self._cooldown = cooldown
        self._timings: dict[PlayerID, DrawTiming] = {}

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def tracked(self) -> int:
        """How many players have timing recorded."""
        return len(self._timings)

    def timing(self, player_id: PlayerID, /) -> DrawTiming:
        """
        Return a player's timing record, creating it if absent.
        """
        record = self._timings.get(player_id)
        if record is None:
            record = DrawTiming.sized(self._config.heuristics.sample_size)
            self._timings[player_id] = record
        return record

    def forget(self, player_id: PlayerID, /) -> None:
        """Drop a player's timing entirely."""
        self._timings.pop(player_id, None)

    def clear(self) -> None:
        """Drop every player's timing."""
        self._timings.clear()

    # ── Recording ─────────────────────────────────────────────────────────────

    def record(
        self, 
        player_id: PlayerID, 
        /, *, 
        now: float | None = None
    ) -> None:
        """
        Note that a player just drew.

        Call after a draw completes, never before: a refused draw says
        nothing about cadence. Does nothing while antibot is disabled.

        Parameters
        ----------
        now : `float` | `None`
            Monotonic timestamp. `None` reads the clock.
        """
        if not self._config.enabled:
            return

        moment = now if now is not None else time.monotonic()
        record = self.timing(player_id)

        if record.last_at is not None:
            record.intervals.append(moment - record.last_at)

        record.last_at          = moment
        record.since_challenge += 1

    def pass_challenge(self, player_id: PlayerID, /) -> None:
        """
        Clear a player's suspicion after they prove they are human.

        Drops the recorded intervals as well as resetting the grace
        counter; keeping them would re-challenge on the first draw past
        the grace period.
        """
        record = self.timing(player_id)
        record.intervals.clear()
        record.since_challenge = 0

        LOG.info("Player %s passed an anti-automation challenge.", player_id)

    # ── Scoring ───────────────────────────────────────────────────────────────

    def score(self, player_id: PlayerID, /) -> Suspicion:
        """
        Score how automated a player's recent cadence looks.

        Returns
        -------
        `Suspicion`
            The weighted score and its breakdown. All zeros, `samples` at
            0, for a player holding fewer than `min_samples` intervals.
        """
        heuristics = self._config.heuristics
        intervals  = list(self.timing(player_id).intervals)

        if len(intervals) < heuristics.min_samples:
            return Suspicion(0.0, 0.0, 0.0, 0.0, 0)

        regularity = self._regularity(intervals)
        promptness = self._promptness(intervals, heuristics)
        volume     = self._volume(intervals, heuristics)

        weighted = (
            regularity * heuristics.regularity_weight
            + promptness * heuristics.promptness_weight
            + volume * heuristics.volume_weight
        )

        return Suspicion(
            score      = weighted / heuristics.total_weight,
            regularity = regularity,
            promptness = promptness,
            volume     = volume,
            samples    = len(intervals),
        )

    def should_challenge(
        self, 
        player_id: PlayerID, 
        /
    ) -> tuple[bool, Suspicion]:
        """
        Decide whether a player should be challenged before drawing.

        Returns
        -------
        `tuple[bool, Suspicion]`
            Whether to challenge, and the score behind it. The score is
            returned either way, so a near miss can still be logged.
            Never challenges while disabled, unscored, inside the grace
            period, or in dry run.
        """
        suspicion = self.score(player_id)

        if not self._config.enabled:
            return False, suspicion

        if not suspicion.is_scored:
            return False, suspicion

        if suspicion.score < self._config.threshold:
            return False, suspicion

        record = self.timing(player_id)
        if record.since_challenge <= self._config.grace_draws:
            LOG.debug(
                "Player %s scored %.2f but is within the challenge grace "
                "period (%d/%d draws).",
                player_id,
                suspicion.score,
                record.since_challenge,
                self._config.grace_draws,
            )
            return False, suspicion

        if self._config.dry_run:
            LOG.info(
                "[DRY RUN] Anti-automation would challenge player %s — %s",
                player_id,
                suspicion,
            )
            return False, suspicion

        LOG.info(
            "Anti-automation challenging player %s — %s",
            player_id,
            suspicion,
        )
        return True, suspicion

    # ── Signals ───────────────────────────────────────────────────────────────

    @staticmethod
    def _regularity(intervals: list[float]) -> float:
        """
        Score how metronomic a set of intervals is.

        The coefficient of variation inverted and clamped, so it is
        scale-free: identical gaps score 1.0, gaps varying by as much as
        their own mean score 0.0.

        Returns
        -------
        `float`
            0.0–1.0.
        """
        mean = fmean(intervals)
        if mean <= 0:
            # Every draw at the same instant — not a cadence a human can
            # produce, so the strongest possible signal.
            return 1.0

        variation = pstdev(intervals) / mean
        return max(0.0, 1.0 - min(variation, 1.0))

    def _promptness(
        self,
        intervals:  list[float],
        heuristics: HeuristicsConfig,
    ) -> float:
        """
        Score how tightly draws sit against the cooldown floor.

        Returns
        -------
        `float`
            The share of intervals landing inside cooldown plus grace,
            0.0–1.0. Zero when no cooldown is configured, there being no
            floor to hug.
        """
        if self._cooldown <= 0:
            return 0.0

        ceiling = self._cooldown + heuristics.promptness_grace
        prompt  = sum(1 for interval in intervals if interval <= ceiling)
        return prompt / len(intervals)

    @staticmethod
    def _volume(
        intervals:  list[float],
        heuristics: HeuristicsConfig,
    ) -> float:
        """
        Score sustained draw rate against `volume_per_hour`.

        Derived from the mean interval rather than a wall-clock count.

        Returns
        -------
        `float`
            0.0–1.0.
        """
        mean = fmean(intervals)
        if mean <= 0:
            return 1.0

        per_hour = 3600.0 / mean
        return min(1.0, per_hour / heuristics.volume_per_hour)
