from __future__ import annotations
from typing import TYPE_CHECKING
import time

import pytest

from api.payments import PaymentThrottle
from api.payments import CooldownsConfig

if TYPE_CHECKING:
    from typing import Callable


SENDER    = 900_001
RECIPIENT = 900_002
OTHER     = 900_003


# ── Clock ─────────────────────────────────────────────────────────────────────

# `PaymentThrottle` is arithmetic on `time.monotonic`, so a test that
# wanted the windows to pass for real would have to sleep through them.
# The clock is process state, which is what `monkeypatch` is for.

class _Clock:
    """A monotonic clock a test advances by hand."""

    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    """Replace `time.monotonic` with a clock the test moves."""
    clock = _Clock()
    monkeypatch.setattr(time, "monotonic", clock)
    return clock


@pytest.fixture
def make_throttle() -> Callable[..., PaymentThrottle]:
    """
    Build a `PaymentThrottle` on the windows a test names.

    Defaults to the shipped pair, 120 seconds globally and 300 per
    recipient, because most of these tests are about how those two
    interact.
    """
    def make(
        global_seconds: float = 120,
        player_seconds: float = 300,
    ) -> PaymentThrottle:
        return PaymentThrottle(
            CooldownsConfig(
                global_seconds = global_seconds,
                player_seconds = player_seconds,
            ),
        )
    return make


@pytest.fixture
def throttle(make_throttle: Callable[..., PaymentThrottle]) -> PaymentThrottle:
    """A throttle on the shipped windows."""
    return make_throttle()


# ── The Global Window ─────────────────────────────────────────────────────────

def test_a_first_payment_is_never_throttled(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    assert throttle.check(SENDER, RECIPIENT) is None


def test_a_payment_inside_the_global_window_is_throttled(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)
    clock.advance(60)

    assert throttle.check(SENDER, OTHER) is not None


def test_a_payment_after_the_global_window_is_allowed(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)
    clock.advance(121)

    assert throttle.check(SENDER, OTHER) is None


def test_the_global_window_reports_the_seconds_left(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)
    clock.advance(20)

    throttled = throttle.check(SENDER, OTHER)

    assert throttled is not None
    assert throttled.retry_after == pytest.approx(100)
    assert throttled.per_player is False


def test_one_senders_window_does_not_reach_another_sender(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)

    assert throttle.check(OTHER, RECIPIENT) is None


# ── The Per-Player Window ─────────────────────────────────────────────────────

def test_the_same_recipient_is_still_throttled_after_the_global_window(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)
    clock.advance(121)

    throttled = throttle.check(SENDER, RECIPIENT)

    assert throttled is not None
    assert throttled.per_player is True
    assert throttled.retry_after == pytest.approx(179)


def test_the_same_recipient_is_allowed_after_the_player_window(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)
    clock.advance(301)

    assert throttle.check(SENDER, RECIPIENT) is None


def test_the_player_window_is_reported_ahead_of_the_global_one(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    """
    Both windows are open on a repeat payment to the same player.

    The per-recipient one is the longer of the two, so reporting the
    global one would tell the player to come back two minutes before
    the payment would actually be allowed.
    """
    throttle.record(SENDER, RECIPIENT)

    throttled = throttle.check(SENDER, RECIPIENT)

    assert throttled is not None
    assert throttled.per_player is True


# ── Disabled Windows ──────────────────────────────────────────────────────────

def test_zero_windows_never_throttle(
    clock:         _Clock,
    make_throttle: Callable[..., PaymentThrottle],
) -> None:
    throttle = make_throttle(global_seconds=0, player_seconds=0)

    throttle.record(SENDER, RECIPIENT)

    assert throttle.check(SENDER, RECIPIENT) is None


def test_a_zero_global_window_leaves_the_player_window_standing(
    clock:         _Clock,
    make_throttle: Callable[..., PaymentThrottle],
) -> None:
    throttle = make_throttle(global_seconds=0)

    throttle.record(SENDER, RECIPIENT)

    assert throttle.check(SENDER, OTHER) is None
    assert throttle.check(SENDER, RECIPIENT) is not None


# ── Housekeeping ──────────────────────────────────────────────────────────────

def test_recording_drops_the_entries_whose_windows_have_passed(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    """
    The maps hold one entry per active sender and per active pair.

    Pruning is invisible from `check`, which answers the same either
    way, so this reads the maps directly. Without it every recipient a
    player has ever paid stays in memory for the life of the process.
    """
    throttle.record(SENDER, RECIPIENT)
    clock.advance(301)
    throttle.record(OTHER, RECIPIENT)

    assert (SENDER, RECIPIENT) not in throttle._pairs
    assert SENDER not in throttle._senders


def test_clearing_forgets_every_window(
    clock:    _Clock,
    throttle: PaymentThrottle,
) -> None:
    throttle.record(SENDER, RECIPIENT)

    throttle.clear()

    assert throttle.check(SENDER, RECIPIENT) is None
