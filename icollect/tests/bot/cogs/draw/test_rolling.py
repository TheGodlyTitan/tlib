from __future__ import annotations
from typing import TYPE_CHECKING
from random import Random
import uuid

import pytest

from database.repositories import (
    DrawHistoryRepository,
    PityRepository,
)

from lib.enums import PrintTier

from pools import PrintPool

from api.draw import (
    DrawRoller,
    DrawBuffer,
)
from api.draw import (
    DrawPoolInconsistencyError,
    DrawPoolUnavailable,
)

from .conftest import (
    FakePoolManager,
    build_config,
)

if TYPE_CHECKING:
    from api.content import Catalog
    from database.types import AsyncSession


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def make_roller(session: AsyncSession, store: Catalog, rng: Random):
    """
    Build a `DrawRoller` over the test catalog with a config of choice.

    On an empty buffer of its own, so the recency windows read the rows
    `log` writes. The roller reads what is buffered ahead of what is
    written, and `test_service.py` covers that half.
    """
    def make(pools, **overrides) -> DrawRoller:
        config = build_config(**overrides)

        return DrawRoller(
            catalog    = store,
            pools      = pools,
            history    = DrawHistoryRepository(session),
            buffer     = DrawBuffer(),
            pity       = PityRepository(session),
            pool_id    = config.pool_id,
            pity_rules = config.pity,
            recency    = config.recency,
            rng        = rng,
        )
    return make


async def log(session: AsyncSession, player_id: int, *print_ids: str) -> None:
    """
    Write draw-log entries, oldest first, so recency has something to avoid.
    """
    history = DrawHistoryRepository(session)
    for print_id in print_ids:
        card_id = print_id.rstrip("a")
        await history.record(
            player_id = player_id,
            print_id  = print_id,
            card_id   = card_id,
            copy_id   = uuid.uuid4(),
            pool_id   = "drawpool",
        )


# ── Rolling ───────────────────────────────────────────────────────────────────

async def test_a_roll_returns_a_print_from_the_pool(
    make_roller,
    make_pools,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"
    assert outcome.pool_id == "drawpool"


async def test_a_roll_reports_the_prints_odds(
    make_roller,
    make_pools,
    player,
) -> None:
    roller = make_roller(
        make_pools({"core-1": 0.25, "core-2": 0.75}), pity={"enabled": False}
    )

    outcome = await roller.roll(player.id)

    assert outcome.odds == pytest.approx(0.25 if outcome.print.id == "core-1" else 0.75)


async def test_a_roll_reports_the_prints_tier(
    make_roller,
    make_pools,
    player,
) -> None:
    # The only print in the pool holds a thousandth of the odds an even
    # share of a one-print pool would, which is three decades down.
    roller = make_roller(
        make_pools({"core-1": 0.001}), pity={"enabled": False}
    )

    outcome = await roller.roll(player.id)

    assert outcome.tier is PrintTier.TIER_3


async def test_the_outcome_resolves_the_graph(
    make_roller,
    make_pools,
    player,
) -> None:
    # The roller resolves the print once and the catalog graph supplies
    # the rest: no second lookup for the card or the set.
    roller = make_roller(make_pools({"holo-4a": 1.0}), pity={"enabled": False})

    outcome = await roller.roll(player.id)

    assert outcome.card.id == "holo-4"
    assert outcome.set.id == "set_holo"


async def test_a_first_roll_reports_one_attempt(
    make_roller,
    make_pools,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    outcome = await roller.roll(player.id)

    assert outcome.attempts == 1
    assert outcome.exhausted is False


async def test_a_print_missing_from_the_catalog_is_a_fault(
    make_roller,
    make_pools,
    player,
) -> None:
    roller = make_roller(make_pools({"ghost": 1.0}), pity={"enabled": False})

    with pytest.raises(DrawPoolInconsistencyError):
        await roller.roll(player.id)


# ── Pool Availability ─────────────────────────────────────────────────────────

async def test_an_empty_pool_is_refused(
    make_roller,
    empty_pools,
    player,
) -> None:
    roller = make_roller(empty_pools, pity={"enabled": False})

    with pytest.raises(DrawPoolUnavailable) as raised:
        await roller.roll(player.id)

    assert raised.value.pool_id == "drawpool"


async def test_an_unknown_pool_is_refused(
    make_roller,
    make_pools,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pool_id="nope",
                         pity={"enabled": False})

    with pytest.raises(DrawPoolUnavailable):
        await roller.roll(player.id)


# ── Pity ──────────────────────────────────────────────────────────────────────

async def test_pity_selects_its_pool_at_the_threshold(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 3)
    outcome = await roller.roll(player.id)

    assert outcome.was_pity is True
    assert outcome.pool_id == "pitypool"


async def test_pity_is_not_selected_below_the_threshold(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}))

    await PityRepository(session).set_pity(player.id, 2)
    outcome = await roller.roll(player.id)

    assert outcome.was_pity is False


async def test_disabled_pity_never_reads_the_counter(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    await PityRepository(session).set_pity(player.id, 99)
    outcome = await roller.roll(player.id)

    assert outcome.was_pity is False


async def test_an_empty_pity_pool_falls_back(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # A misconfigured pity pool must not deny a draw the player earned.
    roller = make_roller(make_pools({"core-1": 1.0}, pity={"holo-4": 0.0}))

    await PityRepository(session).set_pity(player.id, 3)
    outcome = await roller.roll(player.id)

    assert outcome.was_pity is False
    assert outcome.pool_id == "drawpool"


async def test_both_pools_empty_is_refused(
    make_roller,
    make_pool,
    session: AsyncSession,
    player,
) -> None:
    dead = FakePoolManager({
        "drawpool": PrintPool(id="drawpool", print_odds={"core-1": 0.0}),
        "pitypool": PrintPool(id="pitypool", print_odds={"holo-4": 0.0}),
    })
    roller = make_roller(dead)

    await PityRepository(session).set_pity(player.id, 3)

    with pytest.raises(DrawPoolUnavailable):
        await roller.roll(player.id)


# ── Recency ───────────────────────────────────────────────────────────────────

async def test_recency_off_never_excludes(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    await log(session, player.id, "core-1", "core-1", "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"
    assert outcome.attempts == 1


async def test_a_print_window_avoids_the_exact_print(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(
        make_pools({"core-1": 0.5, "core-2": 0.5}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 5, "scope": "print"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 50,
        },
    )

    await log(session, player.id, "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-2"


async def test_a_card_window_avoids_every_variant(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # holo-4 and holo-4a are the same card, so a card-scoped window blocks
    # both — that is the whole difference from a print-scoped one.
    roller = make_roller(
        make_pools({"holo-4": 0.4, "holo-4a": 0.4, "core-1": 0.2}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 5, "scope": "card"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 50,
        },
    )

    await log(session, player.id, "holo-4")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"


async def test_a_global_window_excludes_other_players_draws(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
    make_player,
) -> None:
    other = await make_player()
    roller = make_roller(
        make_pools({"core-1": 0.5, "core-2": 0.5}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": False, "window": 5, "scope": "print"},
            "global": {"enabled": True, "window": 5, "scope": "print"},
            "max_attempts": 50,
        },
    )

    await log(session, other.id, "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-2"


async def test_a_player_window_ignores_other_players_draws(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
    make_player,
) -> None:
    other = await make_player()
    roller = make_roller(
        make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 5, "scope": "print"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 5,
        },
    )

    await log(session, other.id, "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"
    assert outcome.exhausted is False


async def test_the_window_bounds_how_far_back_it_looks(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # A window of 1 remembers only the newest draw, so the older one is fair
    # game again.
    roller = make_roller(
        make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 1, "scope": "print"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 3,
        },
    )

    await log(session, player.id, "core-1", "core-2")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"
    assert outcome.exhausted is False


async def test_an_over_constrained_pool_accepts_a_repeat(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # The load-bearing compromise: a pool smaller than the window has nothing
    # left to offer, and refusing the draw would make a correctly-configured
    # small pool unusable.
    roller = make_roller(
        make_pools({"core-1": 1.0}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 5, "scope": "print"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 4,
        },
    )

    await log(session, player.id, "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.print.id == "core-1"
    assert outcome.exhausted is True
    assert outcome.attempts == 4


async def test_an_exhausted_roll_still_reports_real_odds(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    roller = make_roller(
        make_pools({"core-1": 0.35}),
        pity={"enabled": False},
        recency={
            "player": {"enabled": True, "window": 5, "scope": "print"},
            "global": {"enabled": False, "window": 5, "scope": "print"},
            "max_attempts": 2,
        },
    )

    await log(session, player.id, "core-1")
    outcome = await roller.roll(player.id)

    assert outcome.exhausted is True
    assert outcome.odds == pytest.approx(0.35)


# ── Grants ────────────────────────────────────────────────────────────────────

async def test_a_specific_roll_bypasses_selection(
    make_roller,
    make_pools,
    session: AsyncSession,
    player,
) -> None:
    # No pity, no recency, no rolling — and `attempts` says so.
    roller = make_roller(
        make_pools({"core-1": 1.0}, pity={"holo-4": 1.0}),
        recency={
            "player": {"enabled": True, "window": 5, "scope": "print"},
            "global": {"enabled": True, "window": 5, "scope": "print"},
            "max_attempts": 5,
        },
    )

    await PityRepository(session).set_pity(player.id, 9)
    await log(session, player.id, "holo-4a")

    outcome = await roller.roll_specific("holo-4a")

    assert outcome.print.id == "holo-4a"
    assert outcome.attempts == 0
    assert outcome.was_pity is False


async def test_a_specific_roll_reports_pool_odds(
    make_roller,
    make_pools,
) -> None:
    roller = make_roller(make_pools({"core-1": 0.6}), pity={"enabled": False})

    outcome = await roller.roll_specific("core-1")

    assert outcome.odds == pytest.approx(0.6)


async def test_a_specific_roll_outside_the_pool_reports_zero(
    make_roller,
    make_pools,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    outcome = await roller.roll_specific("holo-4a")

    assert outcome.odds == 0.0


async def test_a_specific_roll_of_an_unknown_print_is_a_fault(
    make_roller,
    make_pools,
) -> None:
    roller = make_roller(make_pools({"core-1": 1.0}), pity={"enabled": False})

    with pytest.raises(DrawPoolInconsistencyError):
        await roller.roll_specific("ghost")
