from __future__ import annotations

from zoneinfo import ZoneInfo
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)
from pathlib import Path

import pytest
import yaml
from sqlalchemy.exc import IntegrityError
from sqlalchemy import update, text

from api.settings import SettingsAPIConfig
from database.errors import DatabaseDecodeError
from database.models import PlayerPreferences
from database.repositories.players.settings import COLUMN_SETTINGS
from lib.enums import (
    NotifyTarget,
    PlayMode,
    Setting,
)

if TYPE_CHECKING:
    from database.models import Player
    from database.types import AsyncSession
    from database.repositories.players import SettingRepository


# Two toggles, so a test can write one and assert the other did not
# move. Every setting is on by default in v2, so "the default" and
# "True" cannot be told apart on a toggle; `MODE` is what does that.
#
# Both have to be settings no revision promotes, because these are
# the suite's `extras` half. `draw_images` stood here until the draw
# page earned its columns, and these two are what is left: neither is
# listed and neither has a consumer.
TOGGLE = Setting.GAME_ANNOUNCEMENTS
OTHER  = Setting.PUBLIC_BALANCES

# The one setting that is not a toggle. Its default is `DYNAMIC` rather
# than any boolean, which is what makes it the member a test reaches
# for when it needs "the default" to be distinguishable from on or off.
MODE = Setting.PLAY_MODE

# None of the three above holds a column of its own, so each of them
# exercises the `extras` half of the row. These two are the promoted
# half: a toggle in a `Boolean` column, and a choice in a
# `StringEnum(TimeZone)` one.
COLUMN = Setting.PAYMENT_RECEIPTS
ZONE   = Setting.ACCOUNT_TIMEZONE


# The config the application actually ships, read for the one check
# that spans it and the schema. Every other case here builds its own
# rows and reads no file.
_SHIPPED = (
    Path(__file__).resolve().parents[3] / "config" / "api" / "settings.yml"
)


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_settings_declares_the_expected_tiers(
    setting_repo: SettingRepository,
) -> None:
    assert setting_repo.PLAYER_KEY == "player_id"
    assert setting_repo._primary_key == ["player_id"]
    assert setting_repo.ORDER_BY == ("player_id",)
    assert not hasattr(setting_repo, "soft_delete")


# ── Routing ───────────────────────────────────────────────────────────────────

def test_every_visible_setting_has_a_column_of_its_own() -> None:
    """
    The shipped config and the schema promote the same settings.

    Read against the shipped file rather than a built config, because
    what this catches cannot be seen from either side alone. A column
    misspelled, or named for anything but its setting's slug, is a
    column `COLUMN_SETTINGS` cannot find: the setting keeps reading
    `extras`, nothing raises, and the column sits there holding
    nothing. The boundary rule drifting the other way shows up here
    too, as a listed setting with no column or a column no player can
    reach.
    """
    shipped = yaml.safe_load(_SHIPPED.read_text(encoding="utf-8"))
    visible = SettingsAPIConfig.model_validate(shipped).visible

    assert COLUMN_SETTINGS == visible


# ── Reading Defaults ──────────────────────────────────────────────────────────

async def test_a_player_with_no_rows_reads_every_default(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    assert await setting_repo.is_enabled(player.id, TOGGLE) is True
    assert await setting_repo.is_enabled(player.id, OTHER) is True
    assert await setting_repo.is_enabled(player.id, COLUMN) is True
    assert await setting_repo.get_value(player.id, MODE) is PlayMode.DYNAMIC
    assert await setting_repo.get_overrides(player.id) == {}


async def test_get_settings_fills_in_every_member(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # A caller indexes the result directly, so a partial mapping would
    # be a KeyError in whichever extension read a setting the player
    # had never touched.
    settings = await setting_repo.get_settings(player.id)

    assert set(settings) == set(Setting)
    assert settings[TOGGLE] is True
    assert settings[MODE] is PlayMode.DYNAMIC


async def test_an_unregistered_player_reads_defaults_rather_than_raising(
    setting_repo: SettingRepository,
) -> None:
    # Every consuming extension reads a setting before it knows whether
    # the ID it holds has an account. "No account" and "changed
    # nothing" are the same answer, so neither is an error.
    assert await setting_repo.is_enabled(999_999_999, TOGGLE) is True
    assert await setting_repo.get_overrides(999_999_999) == {}


async def test_a_null_column_and_an_absent_key_both_read_the_default(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # One row covers every setting, so changing one gives a player a
    # row for all of them. Unset has to resolve to the default or the
    # first write a player made would move every other setting.
    await setting_repo.set_setting(player.id, COLUMN, False)

    assert await setting_repo.is_enabled(player.id, COLUMN) is False
    assert await setting_repo.is_enabled(player.id, OTHER) is True
    assert await setting_repo.get_value(player.id, MODE) is PlayMode.DYNAMIC
    assert await setting_repo.get_overrides(player.id) == {COLUMN: False}


# ── Writing ───────────────────────────────────────────────────────────────────

async def test_a_written_choice_wins_over_the_default(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    await setting_repo.set_setting(player.id, TOGGLE, False)

    assert await setting_repo.is_enabled(player.id, TOGGLE) is False


async def test_a_choice_matching_the_default_is_still_written(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # The stored value is what protects a deliberate choice from a
    # retuned default. Skipping the write because the value happens to
    # agree today would let tomorrow's retune move this player.
    await setting_repo.set_setting(player.id, TOGGLE, True)

    assert await setting_repo.get_overrides(player.id) == {
        TOGGLE: True,
    }


async def test_writing_the_same_setting_twice_updates_one_row(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    await setting_repo.set_setting(player.id, TOGGLE, False)
    await setting_repo.set_setting(player.id, TOGGLE, True)

    assert await setting_repo.get_overrides(player.id) == {
        TOGGLE: True,
    }


async def test_set_settings_writes_every_entry(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    await setting_repo.set_settings(player.id, {
        TOGGLE: False,
        MODE:   PlayMode.PC,
    })

    assert await setting_repo.get_overrides(player.id) == {
        TOGGLE: False,
        MODE:   PlayMode.PC,
    }


async def test_set_settings_spans_both_halves_of_the_row(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # One upsert carries a column assignment and an `extras` merge
    # together, so a mixed write must not drop either half.
    await setting_repo.set_settings(player.id, {
        COLUMN: False,
        TOGGLE: False,
    })

    assert await setting_repo.get_overrides(player.id) == {
        COLUMN: False,
        TOGGLE: False,
    }


async def test_set_settings_rejects_every_entry_or_none(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # Every value is checked before any of them is written, so the
    # caller is not left with half a change committed to their
    # transaction.
    with pytest.raises(ValueError):
        await setting_repo.set_settings(player.id, {
            TOGGLE: False,
            MODE:   True,
        })

    assert await setting_repo.get_overrides(player.id) == {}


async def test_an_empty_set_settings_writes_nothing(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    await setting_repo.set_settings(player.id, {})

    assert await setting_repo.get_overrides(player.id) == {}
    assert await setting_repo.exists(player.id) is False


async def test_every_setting_a_player_changed_is_one_row(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    await setting_repo.set_settings(player.id, {
        COLUMN: False,
        TOGGLE: False,
        MODE:   PlayMode.PC,
    })
    await session.flush()

    assert await setting_repo.count_for(player.id) == 1


async def test_a_write_moves_the_changed_timestamp(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    # `TimestampMixin` refreshes `updated_at` through `onupdate`, which
    # does not fire for the update half of an upsert; `_touched`
    # supplies it instead, and `changed_at` reads it.
    #
    # The row is backdated between the two writes because `func.now()`
    # is second-granularity on SQLite: two writes inside one test would
    # compare equal, and the assertion would hold whether the bump
    # happened or not.
    await setting_repo.set_setting(player.id, TOGGLE, False)
    await session.flush()

    stale = datetime(2020, 1, 1, tzinfo=UTC)
    await session.execute(
        update(PlayerPreferences)
        .where(PlayerPreferences.player_id == player.id)
        .values(updated_at=stale),
    )

    await setting_repo.set_setting(player.id, TOGGLE, True)
    await session.flush()

    row = await session.get(
        PlayerPreferences,
        player.id,
        populate_existing = True,
    )

    assert row.changed_at > stale


async def test_a_setting_for_an_unregistered_player_is_rejected(
    setting_repo: SettingRepository,
) -> None:
    # A row is written on demand but only for a demand a real account
    # made. The upsert is executed rather than queued, so it raises
    # here and not at the flush.
    with pytest.raises(IntegrityError):
        await setting_repo.set_setting(999_999_999, TOGGLE, False)


# ── Isolation ─────────────────────────────────────────────────────────────────

async def test_one_players_settings_are_not_anothers(
    setting_repo: SettingRepository,
    make_player,
    player:       Player,
) -> None:
    other = await make_player()

    await setting_repo.set_setting(player.id, TOGGLE, False)

    assert await setting_repo.is_enabled(player.id, TOGGLE) is False
    assert await setting_repo.is_enabled(other.id, TOGGLE) is True


# ── Removal ───────────────────────────────────────────────────────────────────

async def test_clear_returns_a_player_to_the_defaults(
    setting_repo: SettingRepository,
    make_player,
    player:       Player,
) -> None:
    other = await make_player()
    await setting_repo.set_setting(player.id, TOGGLE, False)
    await setting_repo.set_setting(other.id, TOGGLE, False)

    await setting_repo.clear(player.id)

    assert await setting_repo.is_enabled(player.id, TOGGLE) is True
    assert await setting_repo.is_enabled(other.id, TOGGLE) is False


# ── Value Types ───────────────────────────────────────────────────────────────

async def test_a_mode_is_written_and_read_back_as_its_member(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    await setting_repo.set_setting(player.id, MODE, PlayMode.MOBILE)

    assert await setting_repo.get_value(player.id, MODE) is PlayMode.MOBILE


async def test_a_promoted_setting_lands_in_its_column(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    # Which half of the row a setting uses is `COLUMN_SETTINGS`'
    # answer, read off the schema. A promoted setting written to
    # `extras` instead would read back as unset, and an experimental
    # one has no column to go to.
    await setting_repo.set_setting(player.id, COLUMN, False)
    await setting_repo.set_setting(player.id, TOGGLE, False)
    await session.flush()

    row = await session.get(
        PlayerPreferences,
        player.id,
        populate_existing = True,
    )

    assert row.payment_receipts is False
    assert row.extras == {TOGGLE.value: "false"}


async def test_no_extras_key_names_a_column(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    await setting_repo.set_settings(player.id, {
        COLUMN: False,
        ZONE:   ZoneInfo("Asia/Tokyo"),
        TOGGLE: False,
    })
    await session.flush()

    row = await session.get(
        PlayerPreferences,
        player.id,
        populate_existing = True,
    )
    columns = set(PlayerPreferences.__table__.columns.keys())

    assert not columns & set(row.extras)


async def test_is_enabled_refuses_a_setting_that_is_not_a_toggle(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # Every mode is truthy, so answering would report `MOBILE` as on
    # and tell the caller nothing. Refusing is the only honest answer.
    with pytest.raises(ValueError):
        await setting_repo.is_enabled(player.id, MODE)


async def test_a_value_of_the_wrong_type_is_refused(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # A mode written to a toggle would encode to a slug and read back
    # as off, which corrupts the row rather than returning a wrong
    # answer the caller could notice.
    with pytest.raises(ValueError):
        await setting_repo.set_setting(player.id, TOGGLE, PlayMode.PC)

    with pytest.raises(ValueError):
        await setting_repo.set_setting(player.id, MODE, True)


async def test_an_unreadable_mode_falls_back_to_the_default(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    """
    An `extras` key naming no member reads as the default.

    Retiring a `PlayMode` member leaves every player who chose it
    holding an orphaned slug. Raising would fail the whole of that
    player's settings rather than the one key, and `extras` is where
    the settings nobody has committed to yet live, so the slack
    belongs here.
    """
    await setting_repo.set_setting(player.id, MODE, PlayMode.PC)
    await session.flush()

    await session.execute(
        update(PlayerPreferences)
        .where(PlayerPreferences.player_id == player.id)
        .values(extras={MODE.value: "tablet"}),
    )

    assert await setting_repo.get_value(player.id, MODE) is PlayMode.DYNAMIC
    assert await setting_repo.get_overrides(player.id) == {
        MODE: PlayMode.DYNAMIC,
    }


async def test_an_extras_key_naming_no_setting_is_skipped(
    setting_repo: SettingRepository,
    session,
    player:       Player,
) -> None:
    # Retiring an experimental setting leaves its key behind. The read
    # steps over it rather than failing, which is what makes retiring
    # one cost nothing.
    await setting_repo.set_setting(player.id, TOGGLE, False)
    await session.flush()

    await session.execute(
        update(PlayerPreferences)
        .where(PlayerPreferences.player_id == player.id)
        .values(extras={TOGGLE.value: "false", "quest_refreshes": "true"}),
    )

    assert await setting_repo.get_overrides(player.id) == {
        TOGGLE: False,
    }


# ── The Zone ──────────────────────────────────────────────────────────────────

# `get_timezone` is the read `DailyService`, `DrawService` and
# `AchievementService` all go through, so the narrowing from the stored
# value back to the member is written once rather than three times.

async def test_get_timezone_reads_the_default_without_a_row(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    assert await setting_repo.get_timezone(player.id) is ZoneInfo("Etc/UTC")


async def test_get_timezone_reads_the_members_choice(
    setting_repo: SettingRepository,
    player: Player,
) -> None:
    await setting_repo.set_setting(player.id, ZONE, ZoneInfo("Asia/Tokyo"))

    assert await setting_repo.get_timezone(player.id) is ZoneInfo("Asia/Tokyo")


async def test_get_timezone_raises_when_the_column_names_nothing(
    setting_repo: SettingRepository,
    player:       Player,
    session:      AsyncSession,
) -> None:
    """
    A column naming a retired zone raises rather than falling back.

    The promoted half of the row is typed, and `TimezoneType` refuses a
    value naming no zone on write. `_decode`'s fallback covers `extras` and
    not this, so retiring a zone is a migration that rewrites the rows
    that chose it. Until that migration runs, the read sitting in front of
    every claim and every draw raises for the players who did.
    """
    await setting_repo.set_setting(player.id, ZONE, ZoneInfo("Asia/Tokyo"))
    # Use raw SQL to bypass TimezoneType's validation on write,
    # simulating an invalid value from a legacy migration or direct DB edit.
    await session.execute(
        text(
            "UPDATE player_settings SET account_timezone = 'Mars/Olympus_Mons' "
            "WHERE player_id = :player_id"
        ),
        {"player_id": player.id},
    )

    with pytest.raises(DatabaseDecodeError):
        await setting_repo.get_timezone(player.id)


# ── The Notify Target ─────────────────────────────────────────────────────────

# `get_notify_target` is the read the draw cog goes through to pick a
# destination. No shipped setting takes a `NotifyTarget` yet, so what
# is pinned here is the narrowing itself.

async def test_get_notify_target_refuses_a_setting_that_takes_no_target(
    setting_repo: SettingRepository,
    player:       Player,
) -> None:
    # The narrowing is the whole method, so a caller handing it the
    # wrong member would otherwise get a zone back typed as a target.
    with pytest.raises(ValueError):
        await setting_repo.get_notify_target(player.id, ZONE)
