from __future__ import annotations
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from lib.enums import (
    ContentScope,
    CardRarity,
    PrintTier,
)

from bot.cogs.draw import DrawCogConfig
from api.draw import DrawAPIConfig
from api.draw.rules import (
    HeuristicsConfig,
    RecencyConfig,
)
from bot.cogs.draw.config import RevealConfig

from .conftest import build_config, build_cog_config


SHIPPED_API = Path("config/api/draw.yml")
SHIPPED_COG = Path("config/discord/draw.yml")


# ── The Shipped File ──────────────────────────────────────────────────────────

def test_the_shipped_api_config_validates() -> None:
    # The rules half, loaded from `config/api/`. Every field is required,
    # so a field added to the model without a key added here fails right
    # here rather than at the next startup.
    raw = yaml.safe_load(SHIPPED_API.read_text(encoding="utf-8"))

    assert DrawAPIConfig.model_validate(raw).pool_id == "drawpool"


def test_the_shipped_api_config_populates_every_section() -> None:
    raw = yaml.safe_load(SHIPPED_API.read_text(encoding="utf-8"))

    config = DrawAPIConfig.model_validate(raw)

    sections = (
        "cooldown", "rewards", "discard",
        "pity", "recency", "antibot", "buffer",
    )
    for section in sections:
        assert getattr(config, section) is not None, section


def test_the_shipped_cog_config_validates() -> None:
    # The other half of the same feature, loaded from `config/discord/`.
    raw = yaml.safe_load(SHIPPED_COG.read_text(encoding="utf-8"))

    assert DrawCogConfig.model_validate(raw).enabled is True


def test_the_shipped_cog_config_populates_every_section() -> None:
    raw = yaml.safe_load(SHIPPED_COG.read_text(encoding="utf-8"))

    config = DrawCogConfig.model_validate(raw)

    for section in ("reveal", "broadcast", "challenge", "colors"):
        assert getattr(config, section) is not None, section


def test_the_shipped_antibot_starts_in_dry_run() -> None:
    # A detector that can refuse draws should not arrive live and untuned.
    raw = yaml.safe_load(SHIPPED_API.read_text(encoding="utf-8"))

    config = DrawAPIConfig.model_validate(raw)

    assert config.antibot.enabled is True
    assert config.antibot.dry_run is True
    assert config.antibot.is_active is False


# ── Pools ─────────────────────────────────────────────────────────────────────

def test_pool_ids_includes_the_pity_pool_when_pity_is_on() -> None:
    config = build_config(
        pool_id="main", pity={"enabled": True, "pool_id": "pity"}
    )

    assert config.pool_ids == ("main", "pity")


def test_pool_ids_omits_the_pity_pool_when_pity_is_off() -> None:
    # An empty pity pool only matters if pity can select it.
    config = build_config(pool_id="main", pity={"enabled": False})

    assert config.pool_ids == ("main",)


def test_a_blank_pool_id_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_config(pool_id="")


# ── Thresholds ────────────────────────────────────────────────────────────────

def test_a_broadcast_looser_than_the_reveal_is_rejected() -> None:
    # Both read the same odds, and both are "1 in N" — so getting them the
    # wrong way round is an easy slip and an invisible one to live with. It
    # would announce pulls publicly that the drawer got no reveal for.
    with pytest.raises(ValidationError, match="more common than"):
        build_cog_config(
            reveal={"enabled": True, "threshold": 100_000},
            broadcast={"enabled": True, "threshold": 1_000},
        )


def test_a_broadcast_rarer_than_the_reveal_is_accepted() -> None:
    config = build_cog_config(
        reveal={"enabled": True, "threshold": 1_000},
        broadcast={"enabled": True, "threshold": 100_000},
    )

    assert config.broadcast.threshold < config.reveal.threshold


def test_equal_thresholds_are_accepted() -> None:
    config = build_cog_config(
        reveal={"enabled": True, "threshold": 1_000},
        broadcast={"enabled": True, "threshold": 1_000},
    )

    assert config.reveal.threshold == config.broadcast.threshold


def test_the_comparison_is_skipped_when_either_is_off() -> None:
    # With one disabled the comparison is meaningless rather than wrong.
    config = build_cog_config(
        reveal={"enabled": False, "threshold": 100_000},
        broadcast={"enabled": True, "threshold": 10},
    )

    assert config.broadcast.enabled is True


# ── Reveal ────────────────────────────────────────────────────────────────────

def reveal(**overrides) -> RevealConfig:
    return RevealConfig.model_validate({
        "enabled":   True,
        "image_url": "assets/card_backside.png",
        "threshold": 1_000,
        **overrides,
    })


def test_the_threshold_converts_to_a_probability() -> None:
    assert reveal(threshold=1_000).threshold == pytest.approx(0.001)


@pytest.mark.parametrize(
    ("odds", "covered"),
    [(0.0005, True), (0.001, True), (0.002, False)],
)
def test_covers_gates_on_the_threshold(odds: float, covered: bool) -> None:
    assert reveal(threshold=1_000).covers(odds) is covered


def test_a_disabled_reveal_covers_nothing() -> None:
    # So no caller needs a separate `enabled` check.
    assert reveal(enabled=False).covers(0.0) is False


def test_a_local_image_resolves_to_a_path_and_a_bare_filename() -> None:
    # The previous version stored only the raw string and then called `.name`
    # on it — a `str` has no `.name`, so every hidden draw with a local
    # placeholder raised before it could send.
    config = reveal()

    assert config.is_remote is False
    assert config.local_path == Path("assets/card_backside.png")
    assert config.filename == "card_backside.png"


def test_a_local_image_is_referenced_as_an_attachment() -> None:
    # Discord resolves `attachment://<filename>` against the files sent with
    # the same message, so it must be the basename — not the whole relative
    # path the previous version embedded.
    assert reveal().attachment_url == "attachment://card_backside.png"


def test_a_remote_image_is_used_directly() -> None:
    config = reveal(image_url="https://example.test/back.png")

    assert config.is_remote is True
    assert config.local_path is None
    assert config.filename is None
    assert config.attachment_url == "https://example.test/back.png"


def test_a_missing_local_image_is_rejected_at_load() -> None:
    # Rather than on the first rare pull, which may be days later.
    with pytest.raises(ValidationError, match="Reveal image not found"):
        reveal(image_url="assets/does-not-exist.png")


def test_a_threshold_of_one_is_rejected() -> None:
    with pytest.raises(ValidationError):
        reveal(threshold=1)


# ── Recency ───────────────────────────────────────────────────────────────────

def recency(**overrides) -> RecencyConfig:
    # `global_` is accepted as a spelling of the `global` alias, since
    # `global` is a keyword and cannot be passed as one. Mapped explicitly
    # rather than merged, or the dict would carry both keys and the alias
    # would silently win over the override.
    if "global_" in overrides:
        overrides["global"] = overrides.pop("global_")

    return RecencyConfig.model_validate({
        "player": {"enabled": True, "window": 5, "scope": "card"},
        "global": {"enabled": True, "window": 5, "scope": "print"},
        "max_attempts": 10,
        **overrides,
    })


def test_zero_attempts_is_rejected() -> None:
    # Not a weaker form of avoidance — zero rolls means no draw happens at
    # all, which the previous version accepted and returned None for.
    with pytest.raises(ValidationError):
        recency(max_attempts=0)


def test_a_zero_window_is_rejected() -> None:
    with pytest.raises(ValidationError):
        recency(player={"enabled": True, "window": 0, "scope": "card"})


def test_enabled_is_true_when_either_window_is_on() -> None:
    assert recency(
        player={"enabled": False, "window": 5, "scope": "card"},
    ).enabled is True


def test_enabled_is_false_when_both_windows_are_off() -> None:
    assert recency(
        player={"enabled": False, "window": 5, "scope": "card"},
        global_={"enabled": False, "window": 5, "scope": "print"},
    ).enabled is False


def test_scopes_reports_only_the_active_windows() -> None:
    config = recency(
        player={"enabled": True, "window": 5, "scope": "card"},
        global_={"enabled": False, "window": 5, "scope": "print"},
    )

    assert config.scopes == (ContentScope.CARD,)


@pytest.mark.parametrize("scope", ["set", "expansion", "series"])
def test_an_inexpressible_scope_is_rejected(scope: str) -> None:
    # The draw log records print_id and card_id only. A wider scope would
    # need a catalog lookup per logged row and would exclude hundreds of
    # prints per remembered draw. Caught here rather than silently
    # excluding nothing at draw time.
    with pytest.raises(ValidationError, match="the draw log cannot express"):
        recency(player={"enabled": True, "window": 5, "scope": scope})


def test_an_inexpressible_scope_on_a_disabled_window_is_allowed() -> None:
    # A window that never runs cannot exclude wrongly.
    config = recency(player={"enabled": False, "window": 5, "scope": "series"})

    assert config.player.scope is ContentScope.SERIES


# ── Pity ──────────────────────────────────────────────────────────────────────

def test_pity_counters_coerce_from_slugs() -> None:
    config = build_config(pity={"counters": ["tcg_common", "pkt_common"]})

    assert config.pity.counters == [
        CardRarity.TCG_COMMON, CardRarity.PKT_COMMON
    ]


def test_enabled_pity_with_no_counters_is_rejected() -> None:
    # The counter would never increment, so pity would never fire.
    with pytest.raises(ValidationError):
        build_config(pity={"enabled": True, "counters": []})


def test_disabled_pity_needs_no_counters() -> None:
    config = build_config(pity={"enabled": False, "counters": []})

    assert config.pity.counters == []


# ── Anti-Automation ───────────────────────────────────────────────────────────

def heuristics(**overrides) -> HeuristicsConfig:
    return HeuristicsConfig.model_validate({
        "sample_size":       8,
        "min_samples":       4,
        "regularity_weight": 0.6,
        "promptness_weight": 0.25,
        "volume_weight":     0.15,
        "volume_per_hour":   300,
        "promptness_grace":  2.0,
        **overrides,
    })


def test_all_zero_weights_are_rejected() -> None:
    # It would score every player at zero while reporting itself enabled —
    # configuration that looks active and does nothing.
    with pytest.raises(ValidationError, match="every weight at zero"):
        heuristics(
            regularity_weight=0.0, promptness_weight=0.0, volume_weight=0.0
        )


def test_one_weighted_signal_is_enough() -> None:
    config = heuristics(
        regularity_weight=1.0, promptness_weight=0.0, volume_weight=0.0
    )

    assert config.total_weight == 1.0


def test_min_samples_above_sample_size_is_rejected() -> None:
    # The detector would never hold enough intervals to score.
    with pytest.raises(ValidationError, match="exceeds"):
        heuristics(sample_size=4, min_samples=8)


def test_a_dry_run_is_not_active() -> None:
    config = build_config(antibot={"enabled": True, "dry_run": True})

    assert config.antibot.enabled is True
    assert config.antibot.is_active is False


def test_a_live_detector_is_active() -> None:
    config = build_config(antibot={"enabled": True, "dry_run": False})

    assert config.antibot.is_active is True


def test_a_disabled_detector_is_not_active() -> None:
    config = build_config(antibot={"enabled": False, "dry_run": False})

    assert config.antibot.is_active is False


@pytest.mark.parametrize("options", [1, 6])
def test_challenge_options_are_bounded_to_discords_button_row(options: int) -> None:
    with pytest.raises(ValidationError):
        build_cog_config(challenge={"options": options})


def test_zero_attempts_on_a_challenge_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_cog_config(challenge={"attempts": 0})


def test_no_grace_draws_is_allowed() -> None:
    # Zero is a real choice — challenge again on the very next draw. The
    # allowance is the detector's, because it decides *whether* to
    # challenge; the prompt it raises is the cog's.
    config = build_config(antibot={"grace_draws": 0})

    assert config.antibot.grace_draws == 0


# ── Discard ───────────────────────────────────────────────────────────────────

def test_discard_coins_resolve_by_rarity() -> None:
    config = build_config(discard={"coins": {"tcg_common": 7}})

    assert config.discard.resolve(CardRarity.TCG_COMMON) == 7


def test_an_unlisted_rarity_discards_for_nothing() -> None:
    # The same answer `rarity_rewards` gives: no entry, no payout, and
    # the discard still goes through.
    config = build_config(discard={"coins": {"tcg_common": 7}})

    assert config.discard.resolve(CardRarity.TCG_RARE) == 0


def test_a_negative_discard_payout_is_rejected() -> None:
    # A typo here would reach `system_to_player`, which refuses anything
    # that is not a positive magnitude — at the press, not at load.
    with pytest.raises(ValidationError):
        build_config(discard={"coins": {"tcg_common": -1}})


def test_an_unknown_discard_rarity_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_config(discard={"coins": {"tcg_nonsense": 1}})


def test_the_shipped_discard_table_pays_the_rarities_it_draws() -> None:
    # Every rarity the shipped reward table pays for is a rarity the pool
    # can produce, so each should have a discard value too — a card worth
    # drawing and worth nothing to throw away is a gap, not a decision.
    raw = yaml.safe_load(SHIPPED_API.read_text(encoding="utf-8"))

    config = DrawAPIConfig.model_validate(raw)

    for rarity in config.rewards.rarity_rewards.rarities:
        assert config.discard.resolve(rarity) > 0, rarity


# ── Cooldown ──────────────────────────────────────────────────────────────────

def test_a_zero_rate_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_config(cooldown={"rate": 0})


def test_a_zero_window_is_rejected_on_the_cooldown() -> None:
    with pytest.raises(ValidationError):
        build_config(cooldown={"per_seconds": 0})


# ── Colours ───────────────────────────────────────────────────────────────────

def test_the_shipped_palette_colours_every_tier_distinctly() -> None:
    # `of` reads the field named after the member, so a tier with no field
    # raises here rather than at the first draw that rolls it. Nine
    # different colours, too: a progression a player reads at a glance is
    # not nine names for four.
    raw = yaml.safe_load(SHIPPED_COG.read_text(encoding="utf-8"))

    config  = DrawCogConfig.model_validate(raw)
    palette = {config.colors.of(tier) for tier in PrintTier}

    assert len(palette) == len(PrintTier)


def test_a_malformed_colour_is_rejected_at_load() -> None:
    # A colour is a typo in a YAML file or it is nothing, and the moment to
    # say so is startup.
    with pytest.raises(ValidationError):
        build_cog_config(colors={"tier_3": "lilac"})
