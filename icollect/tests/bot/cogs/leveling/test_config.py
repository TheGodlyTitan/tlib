from __future__ import annotations
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from bot.cogs.leveling import LevelingCogConfig
from api.leveling import LevelingAPIConfig
from lib.enums import Unlock

from .conftest import (
    build_cog_config,
    build_config,
    full_curve,
)


SHIPPED     = Path("config/api/leveling.yml")
SHIPPED_COG = Path("config/discord/leveling.yml")


def shipped() -> LevelingAPIConfig:
    """The config the bot actually loads."""
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))
    return LevelingAPIConfig.model_validate(raw)


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_config_validates() -> None:
    # Every field is required, so a field added to the model without a
    # key added here fails right here rather than at the next startup.
    assert shipped().unlocks[Unlock.WISHLIST] == 5


def test_the_shipped_curve_covers_every_unlock() -> None:
    assert set(shipped().unlocks) == set(Unlock)


def test_the_shipped_curve_matches_the_specified_placeholder_levels() -> None:
    # Only a feature that exists names a level. The rest are null:
    # listed so the enum stays covered, reachable by nobody. They are
    # expected to be retuned as content lands, and this is what makes
    # retuning a deliberate edit rather than a drift nobody noticed.
    #
    # Two have levels now. Grading arrived at 10, above the wishlist,
    # so a player reaches it once they hold copies worth grading.
    assert shipped().unlocks == {
        Unlock.WISHLIST:      5,
        Unlock.QUESTS:        None,
        Unlock.LOTTERY:       None,
        Unlock.TRADING:       None,
        Unlock.MARKETPLACE:   None,
        Unlock.AUCTION_HOUSE: None,
        Unlock.WONDER_SWAP:   None,
        Unlock.CARD_GRADING:  10,
        Unlock.COPY_SHOWCASE: None,
        Unlock.ITEM_SHOP:     None,
        Unlock.FOIL_FORGE:    None,
        Unlock.COINFLIPS:     None,
    }


# ── The Curve ─────────────────────────────────────────────────────────────────

def test_a_curve_missing_an_unlock_is_refused() -> None:
    # Exhaustive rather than defaulting: a member added to the enum
    # and forgotten here would simply never appear on the page, and
    # nothing would report it.
    partial = full_curve(1)
    partial.pop(Unlock.COINFLIPS.value)

    with pytest.raises(ValidationError, match="coinflips"):
        build_config(unlocks=partial)


def test_a_curve_naming_a_level_below_one_is_refused() -> None:
    with pytest.raises(ValidationError, match="wishlist"):
        build_config(unlocks=full_curve(1) | {Unlock.WISHLIST.value: 0})


def test_a_curve_naming_no_level_is_accepted() -> None:
    # Null is the way a feature that does not exist yet stays listed
    # without being promised to anyone.
    curve = full_curve(1) | {Unlock.COINFLIPS.value: None}

    assert build_config(unlocks=curve).unlocks[Unlock.COINFLIPS] is None


def test_an_unknown_unlock_in_the_curve_is_refused() -> None:
    with pytest.raises(ValidationError):
        build_config(unlocks=full_curve(1) | {"teleportation": 3})


# ── The Bar ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("width", [1, 0, -1, 41])
def test_a_bar_width_outside_the_bounds_is_refused(width: int) -> None:
    with pytest.raises(ValidationError):
        build_cog_config(bar_width=width)


@pytest.mark.parametrize("width", [2, 20, 40])
def test_a_bar_width_within_the_bounds_is_accepted(width: int) -> None:
    assert build_cog_config(bar_width=width).bar_width == width


def test_the_shipped_bar_is_twenty_cells() -> None:
    # The client's half of the same feature, loaded from `config/discord/`.
    raw = yaml.safe_load(SHIPPED_COG.read_text(encoding="utf-8"))

    assert LevelingCogConfig.model_validate(raw).bar_width == 20
