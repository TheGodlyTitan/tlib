from __future__ import annotations
from pathlib import Path

import pytest

from errors import ConfigError

from pools import (
    DuplicatePoolIDError,
    EmptyPoolFilterError,
    PoolFilterOverlapError,
    PoolDefinition,
    PoolsConfig,
    PoolError,
)


# ── Definitions ───────────────────────────────────────────────────────────────

def test_a_definition_needs_only_an_id() -> None:
    plain = PoolDefinition(id="plain")

    assert plain.include is None
    assert plain.exclude.is_empty
    assert plain.debug is False


def test_an_empty_include_block_is_rejected() -> None:
    # The block claims "only matches get in" while offering nothing to
    # match. v1 documented this as rejected and never checked it, so an
    # empty include silently matched everything — the opposite.
    with pytest.raises(EmptyPoolFilterError) as raised:
        PoolDefinition(id="broken", include={})

    assert raised.value.pool_id == "broken"


def test_an_absent_include_starts_from_the_whole_catalog() -> None:
    assert PoolDefinition(id="everything", include=None).include is None


def test_an_empty_exclude_is_the_default() -> None:
    assert PoolDefinition(id="plain", exclude={}).exclude.is_empty


# ── Cancelling filters ────────────────────────────────────────────────────────

def test_narrowing_an_included_family_is_allowed() -> None:
    # "Rares, but not commons" — the ordinary idiom. v1 raised on any
    # shared value between include and exclude, which made this, and every
    # config shaped like it, unloadable.
    defn = PoolDefinition(
        id      = "narrowed",
        include = {"rarities": ["tcg_rare", "tcg_common"]},
        exclude = {"rarities": ["tcg_common"]},
    )

    assert defn.include is not None


def test_excluding_every_included_value_is_rejected() -> None:
    with pytest.raises(PoolFilterOverlapError) as raised:
        PoolDefinition(
            id      = "cancelled",
            include = {"rarities": ["tcg_common"]},
            exclude = {"rarities": ["tcg_common", "tcg_rare"]},
        )

    assert raised.value.pool_id == "cancelled"
    assert "rarities" in raised.value.fields


def test_a_cancelled_bitmask_is_rejected() -> None:
    with pytest.raises(PoolFilterOverlapError):
        PoolDefinition(
            id      = "cancelled",
            include = {"flags": ["promo"]},
            exclude = {"flags": ["promo", "error"]},
        )


def test_a_partially_cancelled_bitmask_is_allowed() -> None:
    defn = PoolDefinition(
        id      = "narrowed",
        include = {"flags": ["promo", "error"]},
        exclude = {"flags": ["promo"]},
    )

    assert defn.include is not None


def test_a_cancelled_bool_is_rejected() -> None:
    with pytest.raises(PoolFilterOverlapError):
        PoolDefinition(
            id      = "cancelled",
            include = {"is_secret": True},
            exclude = {"is_secret": True},
        )


def test_opposite_bools_are_allowed() -> None:
    # Redundant, but not contradictory — it still admits something.
    defn = PoolDefinition(
        id      = "fine",
        include = {"is_secret": True},
        exclude = {"is_secret": False},
    )

    assert defn.include is not None


def test_cancelling_on_a_different_field_is_allowed() -> None:
    defn = PoolDefinition(
        id      = "fine",
        include = {"rarities": ["tcg_rare"]},
        exclude = {"flags": ["promo"]},
    )

    assert defn.include is not None


def test_exclude_alone_is_never_a_cancellation() -> None:
    # With no include there is nothing to cancel — everything starts in.
    assert PoolDefinition(id="fine", exclude={"flags": ["promo"]}).include is None


# ── Root config ───────────────────────────────────────────────────────────────

def test_the_root_config_defaults_to_no_pools() -> None:
    config = PoolsConfig()

    assert config.definitions == []
    assert config.prune_zeros is True
    assert config.strict_validation is True
    assert config.warn_odds_deviation == 0.01


def test_duplicate_pool_ids_are_rejected() -> None:
    with pytest.raises(DuplicatePoolIDError) as raised:
        PoolsConfig(definitions=[{"id": "same"}, {"id": "same"}])

    assert raised.value.pool_id == "same"


def test_definitions_are_reachable_by_id() -> None:
    config = PoolsConfig(definitions=[{"id": "first"}, {"id": "second"}])

    assert config.definition("second").id == "second"
    assert config.definition("missing") is None
    assert config.pool_ids == ("first", "second")


# ── Error taxonomy ────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "error",
    [DuplicatePoolIDError, EmptyPoolFilterError, PoolFilterOverlapError],
)
def test_a_config_error_is_catchable_as_either_kind(error: type) -> None:
    # Startup catches `PoolError`; config loading catches `ConfigError`. In
    # v1 the pool config errors were only the second and its runtime error
    # was neither, so `__main__`'s handler caught none of them.
    assert issubclass(error, PoolError)
    assert issubclass(error, ConfigError)


# ── The real file ─────────────────────────────────────────────────────────────

def test_the_shipped_pools_config_loads() -> None:
    # config/pools.yml is what production actually runs; a v2 that cannot
    # read it is not a v2 of anything.
    import yaml

    raw = yaml.safe_load(Path("config/pools.yml").read_text(encoding="utf-8"))
    config = PoolsConfig.model_validate(raw)

    assert config.pool_ids == ("drawpool", "pitypool")
