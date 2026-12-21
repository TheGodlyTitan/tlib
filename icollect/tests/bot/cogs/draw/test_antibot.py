from __future__ import annotations
from collections import deque
from random import Random

import pytest

from lib.enums import PokeBall

from api.draw.antibot import (
    CHALLENGE_ICONS,
    ChallengeRegistry,
    BotDetector,
)

from .conftest import build_config, build_cog_config


PLAYER = 500_001


# Neither the detector nor the registry touches Discord or the database, so
# this suite is pure and fast. That is deliberate: the half of anti-automation
# that has to be *correct* — who gets challenged, and whether an answer is
# accepted — is the half with no I/O in it.


# ── Helpers ───────────────────────────────────────────────────────────────────

def antibot(**overrides):
    """An `AntiBotConfig` with the fields a test cares about."""
    heuristics = overrides.pop("heuristics", {})

    config = build_config(antibot={
        "enabled":     True,
        "threshold":   0.85,
        "dry_run":     False,
        "grace_draws": 10,
        **overrides,
        "heuristics": {
            "sample_size":       8,
            "min_samples":       4,
            "regularity_weight": 0.6,
            "promptness_weight": 0.25,
            "volume_weight":     0.15,
            "volume_per_hour":   300,
            "promptness_grace":  2.0,
            **heuristics,
        },
    })
    return config.antibot


def challenge_config(**overrides):
    """A `ChallengeConfig`, which the cog's half of the feature owns."""
    return build_cog_config(challenge={
        "options":  4,
        "attempts": 2,
        "timeout":  60.0,
        **overrides,
    }).challenge


def feed(detector: BotDetector, intervals: list[float], *, start: float = 0.0) -> None:
    """
    Drive a cadence into a detector.

    Timestamps are supplied rather than slept, so a test can write out a
    scripted rhythm — or a human one — exactly.
    """
    moment = start
    detector.record(PLAYER, now=moment)
    for interval in intervals:
        moment += interval
        detector.record(PLAYER, now=moment)


# ── Recording ─────────────────────────────────────────────────────────────────

def test_a_disabled_detector_records_nothing() -> None:
    detector = BotDetector(antibot(enabled=False))

    feed(detector, [10.0] * 8)

    assert detector.timing(PLAYER).intervals == deque()


def test_intervals_are_derived_from_timestamps() -> None:
    detector = BotDetector(antibot())

    feed(detector, [10.0, 20.0, 30.0])

    assert list(detector.timing(PLAYER).intervals) == [10.0, 20.0, 30.0]


def test_the_first_draw_records_no_interval() -> None:
    # One draw is not a gap.
    detector = BotDetector(antibot())

    detector.record(PLAYER, now=0.0)

    assert list(detector.timing(PLAYER).intervals) == []


def test_intervals_are_bounded_by_sample_size() -> None:
    detector = BotDetector(antibot(heuristics={"sample_size": 3, "min_samples": 2}))

    feed(detector, [1.0] * 10)

    assert len(detector.timing(PLAYER).intervals) == 3


def test_players_are_tracked_independently() -> None:
    detector = BotDetector(antibot())

    detector.record(PLAYER, now=0.0)
    detector.record(PLAYER, now=10.0)
    detector.record(999, now=0.0)

    assert len(detector.timing(PLAYER).intervals) == 1
    assert len(detector.timing(999).intervals) == 0


def test_forgetting_a_player_clears_their_timing() -> None:
    detector = BotDetector(antibot())
    feed(detector, [10.0] * 5)

    detector.forget(PLAYER)

    assert detector.timing(PLAYER).intervals == deque()


# ── Scoring ───────────────────────────────────────────────────────────────────

def test_too_few_samples_scores_nothing() -> None:
    # Which is why nobody is challenged on their first draws.
    detector = BotDetector(antibot(heuristics={"min_samples": 5}))

    feed(detector, [10.0, 10.0])
    suspicion = detector.score(PLAYER)

    assert suspicion.is_scored is False
    assert suspicion.score == 0.0


def test_a_metronomic_cadence_scores_regularity_at_one() -> None:
    # Identical gaps have zero variance, which is the signal in its purest
    # form — and a rhythm no human produces.
    detector = BotDetector(antibot())

    feed(detector, [10.0] * 8)
    suspicion = detector.score(PLAYER)

    assert suspicion.regularity == pytest.approx(1.0)


def test_a_varied_cadence_scores_regularity_low() -> None:
    detector = BotDetector(antibot())

    feed(detector, [4.0, 90.0, 12.0, 300.0, 7.0, 45.0])
    suspicion = detector.score(PLAYER)

    assert suspicion.regularity < 0.4


def test_regularity_is_scale_free() -> None:
    # The property that makes it hard to defeat: a script drawing every 11
    # seconds and one drawing every 11 minutes score identically, so slowing
    # down does not help unless the *variance* rises too.
    fast = BotDetector(antibot())
    slow = BotDetector(antibot())

    feed(fast, [11.0] * 8)
    feed(slow, [660.0] * 8)

    assert fast.score(PLAYER).regularity == pytest.approx(
        slow.score(PLAYER).regularity
    )


def test_hugging_the_cooldown_scores_promptness_at_one() -> None:
    detector = BotDetector(antibot(), cooldown=10.0)

    feed(detector, [10.5] * 8)  # inside the 2.0s grace
    suspicion = detector.score(PLAYER)

    assert suspicion.promptness == pytest.approx(1.0)


def test_waiting_well_past_the_cooldown_scores_promptness_at_zero() -> None:
    detector = BotDetector(antibot(), cooldown=10.0)

    feed(detector, [120.0] * 8)
    suspicion = detector.score(PLAYER)

    assert suspicion.promptness == 0.0


def test_promptness_is_zero_with_no_cooldown_configured() -> None:
    # Without a floor there is nothing to hug, and treating "fast" as
    # suspicious alone would flag whoever happens to be quickest.
    detector = BotDetector(antibot(), cooldown=0.0)

    feed(detector, [0.1] * 8)

    assert detector.score(PLAYER).promptness == 0.0


def test_a_high_rate_scores_volume_at_one() -> None:
    detector = BotDetector(antibot(heuristics={"volume_per_hour": 100}))

    feed(detector, [1.0] * 8)  # 3600/hour
    suspicion = detector.score(PLAYER)

    assert suspicion.volume == pytest.approx(1.0)


def test_a_low_rate_scores_volume_proportionally() -> None:
    detector = BotDetector(antibot(heuristics={"volume_per_hour": 360}))

    feed(detector, [36.0] * 8)  # 100/hour against a 360 ceiling
    suspicion = detector.score(PLAYER)

    assert suspicion.volume == pytest.approx(100 / 360)


def test_the_score_is_the_weighted_mean_of_its_signals() -> None:
    detector = BotDetector(
        antibot(heuristics={
            "regularity_weight": 1.0,
            "promptness_weight": 0.0,
            "volume_weight":     0.0,
        }),
        cooldown = 10.0,
    )

    feed(detector, [10.0] * 8)
    suspicion = detector.score(PLAYER)

    assert suspicion.score == pytest.approx(suspicion.regularity)


def test_the_score_is_bounded_to_one() -> None:
    detector = BotDetector(antibot(), cooldown=1.0)

    feed(detector, [1.0] * 8)

    assert detector.score(PLAYER).score <= 1.0


# ── Deciding ──────────────────────────────────────────────────────────────────

def scripted(**overrides) -> BotDetector:
    """A detector fed a perfectly scripted cadence, past its grace period."""
    detector = BotDetector(antibot(**overrides), cooldown=10.0)
    feed(detector, [10.0] * 30)
    return detector


def test_a_scripted_cadence_is_challenged() -> None:
    challenged, suspicion = scripted().should_challenge(PLAYER)

    assert challenged is True
    assert suspicion.score >= 0.85


def test_a_human_cadence_is_not_challenged() -> None:
    detector = BotDetector(antibot(), cooldown=10.0)
    feed(detector, [15.0, 240.0, 38.0, 1100.0, 22.0, 95.0, 610.0, 47.0])

    challenged, _ = detector.should_challenge(PLAYER)

    assert challenged is False


def test_a_disabled_detector_never_challenges() -> None:
    challenged, _ = scripted(enabled=False).should_challenge(PLAYER)

    assert challenged is False


def test_a_dry_run_scores_but_never_challenges() -> None:
    detector = scripted(dry_run=True)

    challenged, suspicion = detector.should_challenge(PLAYER)

    assert challenged is False
    assert suspicion.score >= 0.85


def test_a_new_player_is_never_challenged() -> None:
    detector = BotDetector(antibot(), cooldown=10.0)

    detector.record(PLAYER, now=0.0)
    challenged, _ = detector.should_challenge(PLAYER)

    assert challenged is False


def test_the_grace_period_suppresses_a_second_challenge() -> None:
    # A still-high score re-challenging on the very next draw reads to the
    # player as an unbreakable loop, which is the failure mode that makes
    # naive versions of this unusable.
    detector = scripted(grace_draws=25)

    detector.pass_challenge(PLAYER)
    feed(detector, [10.0] * 8)

    challenged, _ = detector.should_challenge(PLAYER)

    assert challenged is False


def test_passing_a_challenge_clears_the_score() -> None:
    detector = scripted()

    detector.pass_challenge(PLAYER)

    assert detector.score(PLAYER).is_scored is False


def test_a_challenge_can_fire_again_once_grace_expires() -> None:
    detector = scripted(grace_draws=2)

    detector.pass_challenge(PLAYER)
    feed(detector, [10.0] * 10)

    challenged, _ = detector.should_challenge(PLAYER)

    assert challenged is True


def test_a_raised_threshold_stops_a_borderline_challenge() -> None:
    # A flawless cadence scores exactly 1.0 and still fires at threshold 1.0,
    # because the comparison is `>=`. What a raised threshold buys is
    # immunity for a cadence that is merely *close* to scripted.
    detector = BotDetector(antibot(threshold=1.0), cooldown=10.0)
    feed(detector, [10.0, 10.0, 11.0, 10.0, 10.0, 12.0, 10.0, 10.0] * 3)

    challenged, suspicion = detector.should_challenge(PLAYER)

    assert 0.85 <= suspicion.score < 1.0
    assert challenged is False


# ── Suspicion ─────────────────────────────────────────────────────────────────

def test_suspicion_renders_its_breakdown() -> None:
    # The score alone is not actionable — a log line has to say which signal
    # drove it.
    rendered = str(scripted().score(PLAYER))

    for field in ("score=", "regularity=", "promptness=", "volume=", "samples="):
        assert field in rendered


# ── Challenges ────────────────────────────────────────────────────────────────

def expire(challenge):
    """
    Push a challenge's deadline into the past.

    Stated directly rather than by configuring a tiny timeout and hoping it
    elapses: a sub-millisecond timeout does not reliably pass between the
    issue and the read, so those tests were asserting on a live challenge.
    """
    challenge.deadline = 0.0
    return challenge


def registry(**overrides) -> ChallengeRegistry:
    """A `ChallengeRegistry` with a seeded rng, so answers are predictable."""
    return ChallengeRegistry(challenge_config(**overrides), rng=Random(7))


def test_a_challenge_offers_the_configured_number_of_options() -> None:
    challenge = registry(options=4).issue(PLAYER)

    assert len(challenge.options) == 4


def test_the_answer_is_one_of_the_options() -> None:
    challenge = registry().issue(PLAYER)

    assert challenge.answer in challenge.options


def test_options_are_distinct() -> None:
    # A duplicated icon would make the challenge ambiguous.
    challenge = registry(options=5).issue(PLAYER)

    assert len(set(challenge.options)) == len(challenge.options)


def test_options_are_drawn_from_the_icon_pool() -> None:
    challenge = registry().issue(PLAYER)

    assert set(challenge.options) <= set(CHALLENGE_ICONS)


def test_a_correct_answer_passes() -> None:
    reg = registry()
    challenge = reg.issue(PLAYER)

    assert reg.answer(PLAYER, challenge.answer) is True


def test_passing_clears_the_challenge() -> None:
    reg = registry()
    challenge = reg.issue(PLAYER)

    reg.answer(PLAYER, challenge.answer)

    assert reg.pending(PLAYER) is None


def test_a_wrong_answer_with_attempts_left_reports_retry() -> None:
    # None rather than False: "wrong, try again" leaves the prompt open,
    # where "wrong, that was your last" refuses the draw.
    reg = registry(attempts=2)
    challenge = reg.issue(PLAYER)
    wrong = next(o for o in challenge.options if o is not challenge.answer)

    assert reg.answer(PLAYER, wrong) is None
    assert reg.pending(PLAYER) is not None


def test_the_last_wrong_answer_fails_the_challenge() -> None:
    reg = registry(attempts=1)
    challenge = reg.issue(PLAYER)
    wrong = next(o for o in challenge.options if o is not challenge.answer)

    assert reg.answer(PLAYER, wrong) is False
    assert reg.pending(PLAYER) is None


def test_attempts_count_down() -> None:
    reg = registry(attempts=3)
    challenge = reg.issue(PLAYER)
    wrong = next(o for o in challenge.options if o is not challenge.answer)

    reg.answer(PLAYER, wrong)

    assert reg.pending(PLAYER).remaining == 2


def test_answering_without_a_challenge_fails() -> None:
    assert registry().answer(PLAYER, PokeBall.POKE_BALL) is False


def test_an_expired_challenge_is_not_pending() -> None:
    reg = registry()
    expire(reg.issue(PLAYER))

    assert reg.pending(PLAYER) is None


def test_answering_an_expired_challenge_fails() -> None:
    reg = registry()
    challenge = expire(reg.issue(PLAYER))

    assert reg.answer(PLAYER, challenge.answer) is False


def test_issuing_replaces_an_outstanding_challenge() -> None:
    reg = registry()
    first = reg.issue(PLAYER)
    second = reg.issue(PLAYER)

    assert reg.pending(PLAYER) is second
    assert reg.answer(PLAYER, second.answer) is True


def test_challenges_are_scoped_to_their_player() -> None:
    # Without this a second account could answer the first's challenge,
    # which defeats the whole mechanism.
    reg = registry()
    challenge = reg.issue(PLAYER)

    assert reg.answer(999, challenge.answer) is False
    assert reg.pending(PLAYER) is not None


def test_cancelling_drops_a_challenge() -> None:
    reg = registry()
    reg.issue(PLAYER)

    reg.cancel(PLAYER)

    assert reg.pending(PLAYER) is None


def test_outstanding_counts_only_live_challenges() -> None:
    reg = registry()
    expire(reg.issue(PLAYER))

    assert reg.outstanding == 0


def test_issuing_sweeps_expired_challenges() -> None:
    # Most challenges are never answered — a script hits one and stops — so
    # nothing else would ever remove them.
    reg = registry()
    for player_id in range(5):
        expire(reg.issue(player_id))

    reg.issue(99)

    assert len(reg._pending) == 1
