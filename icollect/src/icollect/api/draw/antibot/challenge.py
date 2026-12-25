from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging
import random
import time

from lib.enums import PokeBall

if TYPE_CHECKING:
    from random import Random
    from lib.types import PlayerID
    from ..rules import ChallengeConfig


__all__ = (
    "Challenge",
    "ChallengeRegistry",
)


LOG = logging.getLogger(__name__)


# What a player is asked to identify. Pokéballs rather than arbitrary
# glyphs: they are already in the icon registry, visually distinct from one
# another at Discord's button size, and thematic. The set is deliberately
# larger than any single challenge needs, so the options differ between
# challenges rather than always being the same four.
CHALLENGE_ICONS: tuple[PokeBall, ...] = tuple(PokeBall)


@dataclass(slots=True)
class Challenge:
    """
    One outstanding "prove you are human" prompt.

    Attributes
    ----------
    player_id : `PlayerID`
        Who must answer.
    answer : `PokeBall`
        The icon they have to pick.
    options : `tuple[PokeBall, ...]`
        Every icon offered, including the answer, in display order.
    deadline : `float`
        Monotonic time the prompt expires at.
    remaining : `int`
        Wrong answers still allowed.
    """

    player_id: PlayerID
    answer:    PokeBall
    options:   tuple[PokeBall, ...]
    deadline:  float
    remaining: int

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def is_expired(self) -> bool:
        """Whether the prompt's window has closed."""
        return time.monotonic() >= self.deadline

    @property
    def is_exhausted(self) -> bool:
        """Whether every allowed attempt has been used."""
        return self.remaining <= 0

    @property
    def seconds_left(self) -> float:
        """Seconds until expiry, floored at zero."""
        return max(0.0, self.deadline - time.monotonic())


class ChallengeRegistry:
    """
    Issues and adjudicates anti-automation challenges.

    Holds the pending challenge per player and nothing else: the view
    renders it, the detector decides when one is warranted.

    The correct icon never leaves this registry and is compared
    server-side, so a component may carry which icon was pressed but
    never whether it is right. One challenge per player at a time;
    issuing a second replaces the first, leaving it unanswerable.
    """

    __slots__ = ("_config", "_rng", "_pending")

    def __init__(
        self,
        config: ChallengeConfig,
        *,
        rng:    Random | None = None,
    ) -> None:
        self._config = config
        self._rng    = rng
        self._pending: dict[PlayerID, Challenge] = {}

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def outstanding(self) -> int:
        """
        Challenges still within their window.

        Expired prompts awaiting the next sweep are not counted.
        """
        return sum(
            1 for challenge in self._pending.values()
            if not challenge.is_expired
        )

    def pending(self, player_id: PlayerID, /) -> Challenge | None:
        """
        Return a player's outstanding challenge, if it is still live.

        Returns
        -------
        `Challenge` | `None`
            Their challenge, or `None` if they have none or it expired.
            An expired one is dropped as a side effect.
        """
        challenge = self._pending.get(player_id)
        if challenge is None:
            return None
        if challenge.is_expired:
            del self._pending[player_id]
            return None
        return challenge

    # ── Issuing ───────────────────────────────────────────────────────────────

    def issue(self, player_id: PlayerID, /) -> Challenge:
        """Create a challenge for a player, replacing any outstanding one."""
        self._sweep()

        options = self._pick_options()
        source  = self._rng if self._rng is not None else random

        challenge = Challenge(
            player_id = player_id,
            answer    = source.choice(options),
            options   = options,
            deadline  = time.monotonic() + self._config.timeout,
            remaining = self._config.attempts,
        )
        self._pending[player_id] = challenge

        LOG.debug(
            "Issued challenge to player %s — answer=%s options=%s",
            player_id,
            challenge.answer.value,
            [option.value for option in options],
        )
        return challenge

    def _pick_options(self) -> tuple[PokeBall, ...]:
        """
        Choose the icons to offer.

        Sampled without replacement, so no icon appears twice and
        successive challenges differ.

        Returns
        -------
        `tuple[PokeBall, ...]`
            The options, in display order.
        """
        source = self._rng if self._rng is not None else random
        count  = min(self._config.options, len(CHALLENGE_ICONS))
        return tuple(source.sample(CHALLENGE_ICONS, count))

    # ── Adjudication ──────────────────────────────────────────────────────────

    def answer(self, player_id: PlayerID, choice: PokeBall, /) -> bool | None:
        """
        Submit an answer.

        Returns
        -------
        `bool` | `None`
            `True` if correct and the challenge is cleared. `False` if the
            challenge is now failed — wrong with no attempts left,
            expired, or never issued. `None` if it was wrong but attempts
            remain, so the caller should re-prompt.
        """
        challenge = self.pending(player_id)
        if challenge is None:
            return False

        if choice is challenge.answer:
            del self._pending[player_id]
            return True

        challenge.remaining -= 1

        if challenge.is_exhausted:
            del self._pending[player_id]
            LOG.info(
                "Player %s failed an anti-automation challenge — out of "
                "attempts.",
                player_id,
            )
            return False

        LOG.debug(
            "Player %s answered a challenge wrongly — %d attempt(s) left.",
            player_id,
            challenge.remaining,
        )
        return None

    def cancel(self, player_id: PlayerID, /) -> None:
        """Drop a player's challenge without adjudicating it."""
        self._pending.pop(player_id, None)

    # ── Internals ─────────────────────────────────────────────────────────────

    def _sweep(self) -> None:
        """
        Drop every expired challenge.

        Called on issue; an unanswered challenge is removed no other way.
        """
        expired = [
            player_id for player_id, challenge in self._pending.items()
            if challenge.is_expired
        ]
        for player_id in expired:
            del self._pending[player_id]
