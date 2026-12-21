"""
The draw simulator.

Rolls real `PrintPool`s, so the arithmetic under test is the real roll —
what this pins is that the run writes nothing, that the tally matches the
odds it was given, and that the two ways of getting it wrong (an unknown
pool, an absurd roll count) are handled rather than raised at a user.
"""
from __future__ import annotations

import pytest

from lib.enums import CardRarity
from pools import PrintPool, UnknownPoolError

from api.analytics import DrawSimulator, MAX_ROLLS


# ── Doubles ───────────────────────────────────────────────────────────────────

class FakeCard:
    def __init__(self, rarity: CardRarity, name: str) -> None:
        self.rarity = rarity
        self.name   = name


class FakePrint:
    def __init__(self, card: FakeCard) -> None:
        self.card = card


class FakeCatalog:
    def __init__(self, prints: dict[str, FakePrint]) -> None:
        self._prints = prints

    def print(self, print_id: str):
        return self._prints.get(print_id)


class Pools:
    def __init__(self, pools: dict[str, PrintPool]) -> None:
        self._pools = pools

    def __contains__(self, pool_id: object) -> bool:
        return pool_id in self._pools

    def get_pool(self, pool_id: str) -> PrintPool:
        return self._pools[pool_id]

    @property
    def pool_ids(self) -> tuple[str, ...]:
        return tuple(self._pools)


COMMON = FakeCard(CardRarity.TCG_COMMON, "Common Card")
RARE   = FakeCard(CardRarity.TCG_RARE, "Rare Card")


@pytest.fixture
def simulator() -> DrawSimulator:
    """
    A pool of nine commons and one rare, all equally weighted, so the
    expected split is 90/10 and a broken tally is obvious.
    """
    odds   = {f"common-{n}": 10.0 for n in range(9)} | {"rare-1": 10.0}
    prints = {f"common-{n}": FakePrint(COMMON) for n in range(9)}
    prints["rare-1"] = FakePrint(RARE)

    return DrawSimulator(
        FakeCatalog(prints),
        Pools({"drawpool": PrintPool(id="drawpool", print_odds=odds)}),
    )


# ── Tallying ──────────────────────────────────────────────────────────────────

def test_every_roll_lands_in_the_tally(simulator: DrawSimulator) -> None:
    result = simulator.simulate("drawpool", rolls=2_000)

    assert result.rolls == 2_000
    assert sum(result.rarities.values()) == 2_000


def test_the_split_tracks_the_odds(simulator: DrawSimulator) -> None:
    """
    Nine commons against one rare at equal weight is 90/10. A wide band,
    because this is a real random roll — it fails on a tally that double
    counts or drops a rarity, not on ordinary variance.
    """
    result = simulator.simulate("drawpool", rolls=20_000)

    assert 85.0 < result.share(CardRarity.TCG_COMMON) < 95.0
    assert 5.0 < result.share(CardRarity.TCG_RARE) < 15.0


def test_rarities_come_back_most_common_first(simulator: DrawSimulator) -> None:
    result = simulator.simulate("drawpool", rolls=5_000)

    assert list(result.rarities) == [CardRarity.TCG_COMMON, CardRarity.TCG_RARE]


def test_coverage_is_reported_against_the_pool(simulator: DrawSimulator) -> None:
    result = simulator.simulate("drawpool", rolls=5_000)

    assert result.pool_prints == 10
    assert result.unique_prints == 10


def test_a_short_run_reports_partial_coverage(simulator: DrawSimulator) -> None:
    result = simulator.simulate("drawpool", rolls=1)

    assert result.unique_prints == 1
    assert result.pool_prints == 10


# ── Share ─────────────────────────────────────────────────────────────────────

def test_share_of_an_unrolled_rarity_is_zero(simulator: DrawSimulator) -> None:
    result = simulator.simulate("drawpool", rolls=10)

    assert result.share(CardRarity.TCG_RARE_HOLO) == 0.0


# ── Bounds ────────────────────────────────────────────────────────────────────

def test_roll_count_is_capped(simulator: DrawSimulator) -> None:
    """
    A typo'd extra digit must not stall the event loop — this runs on the
    same thread that answers interactions.
    """
    result = simulator.simulate("drawpool", rolls=MAX_ROLLS * 10)

    assert result.rolls == MAX_ROLLS


def test_zero_rolls_becomes_one(simulator: DrawSimulator) -> None:
    assert simulator.simulate("drawpool", rolls=0).rolls == 1


def test_unknown_pool_raises_with_the_known_ids(simulator: DrawSimulator) -> None:
    with pytest.raises(UnknownPoolError) as caught:
        simulator.simulate("nosuchpool", rolls=10)

    assert caught.value.pool_id == "nosuchpool"
    assert caught.value.known == ("drawpool",)


# ── Catalog Drift ─────────────────────────────────────────────────────────────

def test_prints_the_catalog_lost_are_counted_but_not_tallied() -> None:
    """
    A pool holding a print the catalog does not is the catalog and the
    pools being out of step. A draw raises on that; a simulation reports
    it as fewer tallied cards than rolls, because inspecting the pool is
    the whole reason the run exists.
    """
    simulator = DrawSimulator(
        FakeCatalog({"known-1": FakePrint(COMMON)}),
        Pools({
            "drawpool": PrintPool(
                id         = "drawpool",
                print_odds = {"known-1": 50.0, "missing-1": 50.0},
            )
        }),
    )

    result = simulator.simulate("drawpool", rolls=500)

    assert result.rolls == 500
    assert result.unique_prints == 2
    assert 0 < sum(result.rarities.values()) < 500
