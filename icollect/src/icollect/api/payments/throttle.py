from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import time

from .config import CooldownsConfig

if TYPE_CHECKING:
    from lib.types import PlayerID


__all__ = (
    "Throttled",
    "PaymentThrottle",
    "payment_throttle",
    "configure_throttle",
)


@dataclass(frozen=True, slots=True)
class Throttled:
    """
    A window a sender has not cleared yet.

    Attributes
    ----------
    retry_after : `float`
        Seconds left on the window, always above zero.
    per_player : `bool`
        Whether the window is the one for this recipient rather than
        the sender's global one.
    """

    retry_after: float
    per_player:  bool


class PaymentThrottle:
    """
    Remembers when each sender last paid, and who they paid.

    In memory and process-local, so a restart forgets every window. A
    lookup is two dict reads, cheap enough to check before touching
    the database.

    Only a completed payment starts a window: `record` is called once
    the transfer has committed, so a refusal never costs a sender
    their next attempt.
    """

    def __init__(self, config: CooldownsConfig) -> None:
        self._config = config

        self._senders: dict[int, float] = {}
        self._pairs:   dict[tuple[int, int], float] = {}

    # ── Checks ────────────────────────────────────────────────────────────────

    def check(
        self,
        sender_id:    PlayerID,
        recipient_id: PlayerID,
    ) -> Throttled | None:
        """
        Report the window this payment has not cleared, if any.

        When both windows are outstanding, the per-recipient one is
        the one reported.

        Returns
        -------
        `Throttled` | `None`
            The outstanding window, or `None` if the payment may
            proceed.
        """
        config = self._config
        sender = int(sender_id)
        pair   = (sender, int(recipient_id))
        now    = time.monotonic()

        remaining = self._remaining(
            self._pairs.get(pair), config.player_seconds, now,
        )
        if remaining:
            return Throttled(remaining, per_player=True)

        remaining = self._remaining(
            self._senders.get(sender), config.global_seconds, now,
        )
        if remaining:
            return Throttled(remaining, per_player=False)

        return None

    @staticmethod
    def _remaining(
        last:   float | None,
        window: float,
        now:    float,
    ) -> float:
        """
        Seconds left on one window, or zero if it has passed.

        Parameters
        ----------
        last : `float` | `None`
            When the window started, on the monotonic clock. `None`
            means no payment has started one.
        window : `float`
            How long the window lasts. Zero removes it.
        now : `float`
            The current monotonic reading, passed in so both windows
            of one check measure against the same instant.

        Returns
        -------
        `float`
            Seconds left, or 0.0 when the window is clear or disabled.
        """
        if last is None or window <= 0:
            return 0.0
        return max(0.0, window - (now - last))

    # ── Recording ─────────────────────────────────────────────────────────────

    def record(
        self,
        sender_id:    PlayerID,
        recipient_id: PlayerID,
    ) -> None:
        """
        Start both of a sender's windows from now.

        Call this only once the payment has gone through. Expired pair
        entries are dropped on the way, which keeps the map from
        growing one entry per recipient a player has ever paid.
        """
        sender = int(sender_id)
        now    = time.monotonic()

        self._senders[sender] = now
        self._pairs[(sender, int(recipient_id))] = now

        self._prune(now)

    def _prune(self, now: float) -> None:
        """Drop every entry whose window has passed."""
        config = self._config

        # ponytail: full scan per payment. A heap keyed by expiry would
        # make it O(log n) if the cooldowns are ever turned down far
        # enough for the maps to grow.
        self._senders = {
            sender: last
            for sender, last in self._senders.items()
            if now - last < config.global_seconds
        }
        self._pairs = {
            pair: last
            for pair, last in self._pairs.items()
            if now - last < config.player_seconds
        }

    def clear(self) -> None:
        """Forget every window, as a restart would."""
        self._senders.clear()
        self._pairs.clear()


# ── Shared State ──────────────────────────────────────────────────────────────

_NO_COOLDOWNS = CooldownsConfig(global_seconds=0, player_seconds=0)

_THROTTLE = PaymentThrottle(_NO_COOLDOWNS)


def payment_throttle() -> PaymentThrottle:
    """
    Return the throttle this process shares.

    Its windows are zero until `configure_throttle` has run, so
    nothing is refused before then.
    """
    return _THROTTLE


def configure_throttle(config: CooldownsConfig, /) -> PaymentThrottle:
    """
    Replace the shared throttle with one built from config.

    Replaced rather than mutated, so every window in flight is
    forgotten. Called once, by `iCollectAPI.__init__`: a second call
    would orphan the throttle the first handed out.
    """
    global _THROTTLE
    _THROTTLE = PaymentThrottle(config)
    return _THROTTLE
