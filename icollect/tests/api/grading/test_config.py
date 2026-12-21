from __future__ import annotations
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from lib.enums import (
    CardRarity,
    CopyGrade,
    Currency,
)

from api.grading import (
    GradingAPIConfig,
    DurationConfig,
    CostConfig,
)


SHIPPED = Path("config/api/grading.yml")

# A rarity the shipped tables deliberately do not list. `CardRarity`
# has 49 members and `grading.yml` prices four, so the default is the
# path 45 of them take.
UNLISTED = CardRarity.TCG_RARE_HOLO_EX


def _grades(**overrides) -> dict[str, int]:
    return {"fine": 20, "near_mint": 4} | overrides


def _fields(**overrides) -> dict:
    return {
        "slots":     3,
        "costs":     {"currency": "coin", "default": 500},
        "durations": {"default": 3600},
        "grades":    _grades(),
    } | overrides


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_config_validates() -> None:
    # The file the bot actually loads. Every field is required, so a
    # field added to the model without a key added here fails right
    # here rather than at the next startup.
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    config = GradingAPIConfig.model_validate(raw)

    assert config.slots == 3


def test_the_shipped_config_prices_in_a_real_currency() -> None:
    raw = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))

    assert GradingAPIConfig.model_validate(raw).costs.currency is Currency.COIN


def test_the_shipped_curve_covers_every_grade_but_ungraded() -> None:
    """
    The weight table is exhaustive over the gradeable tiers.

    Not enforced by the model, which only asks for one positive
    weight: a partial curve is a legitimate thing to configure. It is
    asserted here because the shipped file is meant to be the complete
    curve, so a member added to `CopyGrade` and forgotten in the YAML
    is found now rather than by never being rolled.
    """
    raw    = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))
    config = GradingAPIConfig.model_validate(raw)

    expected = set(CopyGrade) - {CopyGrade.UNGRADED}
    assert set(config.grades) == expected


# ── Cost Resolution ───────────────────────────────────────────────────────────

def test_a_listed_rarity_costs_what_the_table_says() -> None:
    costs = CostConfig(
        currency  = Currency.COIN,
        default   = 500,
        by_rarity = {CardRarity.TCG_COMMON: 250},
    )

    assert costs.resolve(CardRarity.TCG_COMMON) == 250


def test_an_unlisted_rarity_costs_the_default() -> None:
    """
    An unlisted rarity is priced, not free.

    The one difference from `DiscardConfig`, whose resolver returns 0.
    A grading cost of zero would make 45 of the 49 rarities free to
    grade, so the default is required rather than implied.
    """
    costs = CostConfig(
        currency  = Currency.COIN,
        default   = 500,
        by_rarity = {CardRarity.TCG_COMMON: 250},
    )

    assert costs.resolve(UNLISTED) == 500


def test_the_cost_table_may_list_nothing_at_all() -> None:
    costs = CostConfig(currency=Currency.COIN, default=500)

    assert costs.resolve(CardRarity.TCG_COMMON) == 500


def test_the_cost_default_is_required() -> None:
    with pytest.raises(ValidationError):
        CostConfig(currency=Currency.COIN)


@pytest.mark.parametrize("cost", [0, -1])
def test_a_cost_below_one_is_refused(cost: int) -> None:
    with pytest.raises(ValidationError):
        CostConfig(currency=Currency.COIN, default=cost)

    with pytest.raises(ValidationError):
        CostConfig(
            currency  = Currency.COIN,
            default   = 500,
            by_rarity = {CardRarity.TCG_COMMON: cost},
        )


# ── Duration Resolution ───────────────────────────────────────────────────────

def test_a_listed_rarity_takes_what_the_table_says() -> None:
    durations = DurationConfig(
        default   = 3600,
        by_rarity = {CardRarity.TCG_RARE_HOLO: 21_600},
    )

    assert durations.resolve(CardRarity.TCG_RARE_HOLO) == 21_600


def test_an_unlisted_rarity_takes_the_default() -> None:
    durations = DurationConfig(
        default   = 3600,
        by_rarity = {CardRarity.TCG_RARE_HOLO: 21_600},
    )

    assert durations.resolve(UNLISTED) == 3600


@pytest.mark.parametrize("seconds", [0, -1])
def test_a_duration_below_one_second_is_refused(seconds: int) -> None:
    # No submission is instant: a zero duration would make a slot
    # claimable on the render that follows the submit.
    with pytest.raises(ValidationError):
        DurationConfig(default=seconds)

    with pytest.raises(ValidationError):
        DurationConfig(
            default   = 3600,
            by_rarity = {CardRarity.TCG_COMMON: seconds},
        )


# ── The Weight Curve ──────────────────────────────────────────────────────────

def test_grade_names_resolve_to_members() -> None:
    # The one enum map in the config keyed on a member's name. See
    # `resolve_grade_names` for why a float enum cannot be keyed by
    # value here.
    config = GradingAPIConfig.model_validate(_fields())

    assert config.grades == {CopyGrade.FINE: 20, CopyGrade.NEAR_MINT: 4}


def test_a_grade_name_is_read_case_insensitively() -> None:
    config = GradingAPIConfig.model_validate(_fields(grades={"GEM_MINT": 1}))

    assert config.grades == {CopyGrade.GEM_MINT: 1}


def test_a_key_naming_no_grade_is_refused() -> None:
    with pytest.raises(ValidationError, match="is not a grade"):
        GradingAPIConfig.model_validate(_fields(grades={"flawless": 1}))


def test_a_curve_already_keyed_by_member_is_passed_through() -> None:
    # What a test building a config from a literal writes, so neither
    # spelling needs the other.
    config = GradingAPIConfig.model_validate(
        _fields(grades={CopyGrade.MINT: 2}),
    )

    assert config.grades == {CopyGrade.MINT: 2}


def test_an_empty_curve_is_refused() -> None:
    with pytest.raises(ValidationError, match="at least one grade"):
        GradingAPIConfig.model_validate(_fields(grades={}))


def test_a_curve_naming_ungraded_is_refused() -> None:
    """
    `UNGRADED` is not a tier a card can be rolled into.

    It exists so an ungraded copy has an icon to resolve, and
    `copies.grade` carries a CHECK rejecting its value of zero — so a
    submission that rolled it could be paid for and never claimed.
    """
    with pytest.raises(ValidationError, match="cannot name ungraded"):
        GradingAPIConfig.model_validate(_fields(grades={"ungraded": 5}))


def test_an_all_zero_curve_is_refused() -> None:
    # `random.choices` reports this as a ValueError from inside a
    # submission. Startup is where it costs nothing to find.
    with pytest.raises(ValidationError, match="at least one positive weight"):
        GradingAPIConfig.model_validate(
            _fields(grades={"fine": 0, "near_mint": 0}),
        )


def test_a_negative_weight_is_refused() -> None:
    with pytest.raises(ValidationError, match="cannot be negative"):
        GradingAPIConfig.model_validate(
            _fields(grades={"fine": 20, "near_mint": -1}),
        )


def test_a_zero_weight_beside_a_positive_one_is_allowed() -> None:
    # A tier an operator has turned off rather than deleted.
    config = GradingAPIConfig.model_validate(
        _fields(grades={"fine": 20, "pristine": 0}),
    )

    assert config.grades[CopyGrade.PRISTINE] == 0


# ── Slots ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("slots", [0, -1])
def test_a_slot_count_below_one_is_refused(slots: int) -> None:
    with pytest.raises(ValidationError):
        GradingAPIConfig.model_validate(_fields(slots=slots))


def test_the_slot_ceiling_is_not_a_bound_on_the_field() -> None:
    """
    The 25-option limit is a cross-section check, not a field bound.

    The slot count is a game rule and the ceiling is this client's
    select limit — the same situation as the wishlist cap, and settled
    the same way. `ICollectConfig.validate_grading_fits_one_select` is
    what refuses it, so the model alone accepts a board no Discord
    select could draw.
    """
    assert GradingAPIConfig.model_validate(_fields(slots=99)).slots == 99
