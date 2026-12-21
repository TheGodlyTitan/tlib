from __future__ import annotations

import pytest

from bot.embeds import (
    progress_bar,
    LevelEmbed,
)
from api.leveling import (
    PlayerProgression,
    NextUnlock,
)
from lib.enums import Unlock

from .conftest import (
    FakeIcons,
    FakeUser,
)


def build_progression(**overrides) -> PlayerProgression:
    """
    Build a `PlayerProgression`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `PlayerProgression`
        The snapshot to render.
    """
    fields = {
        "level":       3,
        "xp":          1_234,
        "progress":    0.5,
        "is_max":      False,
        "unlocked":    frozenset({Unlock.WISHLIST, Unlock.LOTTERY}),
        "next_unlock": NextUnlock(unlock=Unlock.TRADING, level=4),
    }
    return PlayerProgression(**(fields | overrides))


def render(**overrides) -> LevelEmbed:
    """Render a `LevelEmbed` over a progression the test describes."""
    return LevelEmbed(
        FakeIcons(),
        build_progression(**overrides),
        FakeUser(700_001),
        bar_width = 20,
    )


def field(embed: LevelEmbed, name: str) -> str:
    """
    The value of the one field whose name contains `name`.

    Field names carry an icon placeholder and spacing, so a test asks
    by the word rather than by the whole string.
    """
    for entry in embed.fields:
        if name in (entry.name or ""):
            return entry.value or ""
    raise AssertionError(f"no field named {name!r} in {embed.fields}")


# ── The Bar ───────────────────────────────────────────────────────────────────

def cells(fraction: float, width: int = 10) -> tuple[int, int]:
    """
    How many full and how many empty cells the bar draws.

    Counted off the placeholders `FakeIcons` returns rather than
    compared against a whole expected string: the cell at each end is a
    different piece of art from the ones between, so restating the bar
    literally would restate the function's own assembly order back at
    it. `test_the_bar_is_capped_at_both_ends` is what pins that.

    Parameters
    ----------
    fraction : `float`
        How much of the bar to fill.
    width : `int`
        How many cells to draw.

    Returns
    -------
    `tuple[int, int]`
        The full count and the empty count.
    """
    drawn = progress_bar(FakeIcons(), fraction, width)
    return drawn.count(":progress_full_"), drawn.count(":progress_empty_")


@pytest.mark.parametrize(
    ("fraction", "filled"),
    [
        (0.0,  0),
        (0.5,  5),
        (1.0,  10),
        (0.26, 3),  # rounds to nearest cell
        (0.94, 9),
    ],
)
def test_the_bar_fills_to_the_fraction(fraction: float, filled: int) -> None:
    assert cells(fraction) == (filled, 10 - filled)


def test_the_bar_is_capped_at_both_ends() -> None:
    # The art is three pieces per state: the first cell is a left cap
    # and the last a right cap, whatever each one's fill is.
    drawn = progress_bar(FakeIcons(), 0.5, 10)

    assert drawn.startswith(":progress_full_left:")
    assert drawn.endswith(":progress_empty_right:")
    assert drawn.count("_mid:") == 8


def test_the_narrowest_bar_is_its_two_caps() -> None:
    # `LevelingCogConfig` floors `bar_width` at 2 for this reason: there is
    # no room for a middle piece, and a width of 1 would draw a left
    # cap and a right cap in a single cell's space.
    drawn = progress_bar(FakeIcons(), 1.0, 2)

    assert drawn == ":progress_full_left::progress_full_right:"


def test_a_cell_exactly_half_full_rounds_to_even() -> None:
    # `round` is banker's rounding, so a tie goes to the even cell
    # count: 2.5 cells draws 2, not 3. Pinned rather than corrected —
    # one cell either way is invisible on a bar meant to read as an
    # estimate, and the alternative is hand-rolling a rounding rule.
    assert cells(0.25) == (2, 8)
    assert cells(0.35) == (4, 6)


@pytest.mark.parametrize("fraction", [-1.0, -0.001, 1.001, 42.0])
def test_a_fraction_outside_the_range_still_draws_a_full_width_bar(
    fraction: float,
) -> None:
    # Clamped rather than trusted. A bar of the wrong length would
    # break the embed's layout, and a negative cell count would
    # silently draw nothing at all.
    assert sum(cells(fraction)) == 10


def test_the_bar_is_drawn_at_the_configured_width() -> None:
    assert sum(cells(0.5, 7)) == 7


# ── The Page ──────────────────────────────────────────────────────────────────

def test_the_page_shows_the_level_and_the_xp() -> None:
    value = field(render(level=3, xp=1_234), "Progress")

    assert "`3`" in value
    assert "1,234" in value


def test_the_page_never_states_what_the_next_level_costs() -> None:
    # The specified behaviour: a player estimates from the bar. The
    # figures that would let them do arithmetic instead are not on the
    # type at all, so this pins that no page recomputed them.
    progression = build_progression(level=2, xp=200, progress=0.4)

    for absent in ("xp_to_next", "xp_into_level", "xp_for_level"):
        assert not hasattr(progression, absent)


def test_the_page_draws_the_bar() -> None:
    value = field(render(progress=0.5), "Progress")

    assert ":progress_full_" in value
    assert ":progress_empty_" in value


def test_a_maxed_player_gets_a_full_bar_and_is_told_so() -> None:
    value = field(render(is_max=True, progress=1.0), "Progress")

    assert ":progress_empty_" not in value
    assert "max level" in value


# ── The Next Unlock ───────────────────────────────────────────────────────────

def test_the_next_unlock_is_named_with_its_level() -> None:
    value = field(
        render(next_unlock=NextUnlock(unlock=Unlock.AUCTION_HOUSE, level=5)),
        "Next Unlock",
    )

    assert "Auction House" in value
    assert "`5`" in value


def test_the_next_unlock_field_reports_how_many_are_held() -> None:
    value = field(
        render(unlocked=frozenset({Unlock.WISHLIST, Unlock.LOTTERY})),
        "Next Unlock",
    )

    assert "2 unlocked so far" in value


def test_the_field_is_dropped_once_everything_is_unlocked() -> None:
    embed = render(next_unlock=None)

    assert all("Next Unlock" not in (f.name or "") for f in embed.fields)
