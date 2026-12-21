from __future__ import annotations

from zoneinfo import ZoneInfo

import pytest

from lib.enums import (
    NotifyTarget,
    SettingGroup,
    SettingSpec,
    PlayMode,
    SETTINGS,
    Setting,
)


# Which page each setting belongs to, restated here rather than read
# off `SETTINGS`. A test that derived this from the table would pass
# whatever the table said, including after a setting was moved to the
# wrong page by accident.
EXPECTED_GROUPS = {
    Setting.PLAY_MODE:          SettingGroup.GENERAL,
    Setting.ACCOUNT_TIMEZONE:   SettingGroup.GENERAL,
    Setting.GAME_ANNOUNCEMENTS: SettingGroup.GENERAL,
    Setting.DRAW_IMAGES:        SettingGroup.DRAW,
    Setting.DRAW_BROADCAST:     SettingGroup.DRAW,
    Setting.DRAW_REVEALS:       SettingGroup.DRAW,
    Setting.CONFIRM_DISCARDS:   SettingGroup.DRAW,
    Setting.LEVEL_UP_MESSAGES:  SettingGroup.LEVELING,
    Setting.PUBLIC_PROFILE:     SettingGroup.PROFILE,
    Setting.PUBLIC_BALANCES:    SettingGroup.PROFILE,
    Setting.PUBLIC_VIEWS:       SettingGroup.PROFILE,
    Setting.ACCEPT_PAYMENTS:    SettingGroup.PAYMENTS,
    Setting.PAYMENT_RECEIPTS:   SettingGroup.PAYMENTS,
    Setting.PUBLIC_WISHLIST:    SettingGroup.WISHLIST,
    Setting.ACHIEVEMENT_NOTIFICATIONS:
                                SettingGroup.ACHIEVEMENTS,
    Setting.CONFIRM_GRADING:    SettingGroup.GRADING,
    Setting.GRADING_NOTIFICATIONS:
                                SettingGroup.GRADING,
    Setting.PUBLIC_BINDER:      SettingGroup.BINDER,
}

# The settings that are not toggles, one per choice enum.
MODE   = Setting.PLAY_MODE
ZONE   = Setting.ACCOUNT_TIMEZONE
TARGET = Setting.LEVEL_UP_MESSAGES
EARNED = Setting.ACHIEVEMENT_NOTIFICATIONS


# ── Members ───────────────────────────────────────────────────────────────────

def test_every_setting_has_a_spec() -> None:
    # `SETTINGS` is the only source of a page, a default and a type,
    # and `Setting.spec` raises `KeyError` on a member missing from it.
    # Adding a member and forgetting the table would otherwise surface
    # as a failed command.
    assert set(SETTINGS) == set(Setting)


def test_every_setting_has_a_description() -> None:
    assert all(setting.spec.description for setting in Setting)


def test_a_settings_value_is_its_name_as_a_slug() -> None:
    # The value is what `player_settings` stores, so it is schema.
    assert all(setting.value == setting.name.lower() for setting in Setting)


# ── Grouping ──────────────────────────────────────────────────────────────────

def test_every_setting_is_on_the_page_it_belongs_to() -> None:
    assert {setting: setting.group for setting in Setting} == EXPECTED_GROUPS


def test_general_is_the_first_page() -> None:
    # Declaration order is menu order and `GENERAL` is where the menu
    # opens, so a reordering that moved it would land a player on a
    # feature page.
    assert next(iter(SettingGroup)) is SettingGroup.GENERAL


def test_a_feature_setting_sits_on_the_features_own_page() -> None:
    # Both read as profile settings from their names, and both govern
    # a screen of their own rather than the profile.
    assert Setting.PUBLIC_WISHLIST.group is SettingGroup.WISHLIST
    assert Setting.PUBLIC_BINDER.group is SettingGroup.BINDER


def test_the_payment_settings_are_not_on_the_profile_page() -> None:
    # Both pages hold a player-facing toggle with a one-line
    # description, and `PUBLIC_BALANCES` and `PAYMENT_RECEIPTS` are
    # both about what other players get from you — so a page rendering
    # the wrong one would look right.
    assert Setting.PAYMENT_RECEIPTS.group is SettingGroup.PAYMENTS
    assert Setting.PUBLIC_BALANCES.group is SettingGroup.PROFILE


# ── Labels ────────────────────────────────────────────────────────────────────

def test_a_label_is_its_name_in_title_case() -> None:
    assert Setting.PUBLIC_WISHLIST.label == "Public Wishlist"


def test_a_spec_label_overrides_the_derived_one() -> None:
    # Title case produces neither the hyphen the one copy asks for nor
    # the wording the other does.
    assert Setting.LEVEL_UP_MESSAGES.label == "Level-Up Messages"
    assert Setting.PUBLIC_VIEWS.label == "View Counts"


def test_every_setting_has_a_non_empty_label() -> None:
    assert all(setting.label for setting in Setting)


# ── Types ─────────────────────────────────────────────────────────────────────

def test_only_the_choice_settings_are_not_toggles() -> None:
    not_toggles = {
        setting for setting in Setting
        if not setting.spec.is_toggle
    }

    assert not_toggles == {MODE, ZONE, TARGET, EARNED}


def test_a_toggles_type_is_bool() -> None:
    assert Setting.DRAW_IMAGES.spec.kind is bool


def test_a_mode_setting_takes_its_own_enum() -> None:
    assert MODE.spec.kind is PlayMode


def test_the_timezone_setting_takes_its_own_enum() -> None:
    assert ZONE.spec.kind is ZoneInfo


def test_the_level_up_setting_takes_a_notify_target() -> None:
    assert TARGET.spec.kind is NotifyTarget


def test_a_toggle_offers_no_choices() -> None:
    # A toggle is changed by inverting it, so there is nothing for the
    # mode modal to list — and an empty tuple is what keeps the view
    # from opening one.
    assert Setting.DRAW_IMAGES.spec.choices == ()


def test_a_mode_setting_offers_every_member_in_order() -> None:
    assert MODE.spec.choices == tuple(PlayMode)


def test_no_choice_setting_offers_more_than_a_select_holds() -> None:
    # `SettingModeModal` renders one option per choice and a Discord
    # select takes twenty-five, so a twenty-sixth member would build a
    # modal the API refuses — at the moment the player opens it, with
    # nothing earlier to notice.
    for setting in Setting:
        assert len(setting.spec.choices) <= 25


# ── Defaults ──────────────────────────────────────────────────────────────────

def test_every_toggle_is_on_by_default() -> None:
    toggles = [
        setting for setting in Setting
        if setting.spec.is_toggle
    ]

    assert toggles
    assert all(setting.default is True for setting in toggles)


def test_play_mode_defaults_to_dynamic() -> None:
    assert MODE.default is PlayMode.DYNAMIC


def test_the_timezone_defaults_to_utc() -> None:
    # What a player who never set one is measured in, and what
    # `DailyService` falls back to, so it has to be the zone the rest
    # of the feature's prose claims.
    assert ZONE.default == ZoneInfo("Etc/UTC")


def test_level_up_messages_defaults_to_the_channel() -> None:
    # The followup a player already got before the setting offered
    # anywhere else, so the default is what they were already on.
    assert TARGET.default is NotifyTarget.CHANNEL


def test_achievement_notifications_defaults_to_a_dm() -> None:
    # The one notification the proposal puts in a DM by default: a
    # player who earned something is often mid-draw, and the earned
    # embed would otherwise land under the card they just pulled.
    assert EARNED.default is NotifyTarget.DM


def test_every_default_is_of_its_settings_own_type() -> None:
    # `kind` is read off `default`, so this is what notices a spec
    # whose default was changed to the wrong type rather than one
    # whose type was declared wrongly — there is no second field to
    # disagree with.
    assert all(
        isinstance(setting.default, setting.spec.kind)
        for setting in Setting
    )


# ── Storage ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("value, stored", [(True, "true"), (False, "false")])
def test_a_toggle_is_stored_as_a_word(value: bool, stored: str) -> None:
    assert Setting.DRAW_IMAGES.spec.encode(value) == stored


@pytest.mark.parametrize("mode", list(PlayMode))
def test_a_mode_is_stored_as_its_slug(mode: PlayMode) -> None:
    assert MODE.spec.encode(mode) == mode.value


@pytest.mark.parametrize("zone", [
    ZoneInfo("Etc/UTC"),
    ZoneInfo("America/Chicago"),
    ZoneInfo("Asia/Tokyo"),
    ZoneInfo("Europe/London"),
])
def test_a_zone_is_stored_as_its_iana_key(zone: ZoneInfo) -> None:
    assert ZONE.spec.encode(zone) == zone.key


def test_every_setting_round_trips_its_default() -> None:
    # The column is one text field holding every type, so a default
    # that does not survive encode-then-decode is a setting whose rows
    # read back as something else.
    for setting in Setting:
        spec = setting.spec

        assert spec.decode(spec.encode(setting.default)) == setting.default


def test_an_unreadable_toggle_reads_as_off() -> None:
    # Anything that is not the stored word for True is False, so a
    # toggle can never fail to decode.
    assert Setting.DRAW_IMAGES.spec.decode("banana") is False


def test_an_unreadable_mode_raises() -> None:
    # The repository catches this and falls back to the default; the
    # spec's job is to refuse rather than to guess.
    with pytest.raises(ValueError):
        MODE.spec.decode("tablet")


# ── Play Modes ────────────────────────────────────────────────────────────────

def test_every_mode_has_a_label_and_a_description() -> None:
    assert all(mode.label and mode.description for mode in PlayMode)


def test_pc_keeps_its_initialism() -> None:
    # The reason the labels are a table: `"pc".title()` is `Pc`.
    assert PlayMode.PC.label == "PC"


# ── Notify Targets ────────────────────────────────────────────────────────────

# No shipped setting takes a `NotifyTarget` yet, so the spec below is
# built here. What it pins is that the enum satisfies everything
# `SettingSpec` asks of a choice, which is what the first setting to
# default to one will rely on.
TARGETED = SettingSpec(
    group       = SettingGroup.LEVELING,
    default     = NotifyTarget.CHANNEL,
    description = "Where a message goes.",
)


def test_every_target_has_a_label_and_a_description() -> None:
    assert all(target.label and target.description for target in NotifyTarget)


def test_dm_keeps_its_initialism() -> None:
    # The reason the labels are a table: `"dm".title()` is `Dm`.
    assert NotifyTarget.DM.label == "DM"


def test_every_target_description_fits_a_select_option() -> None:
    assert all(len(target.description) <= 100 for target in NotifyTarget)


def test_a_target_is_stored_as_its_slug() -> None:
    assert all(
        SettingSpec.encode(target) == target.value
        for target in NotifyTarget
    )


def test_a_setting_defaulting_to_a_target_is_not_a_toggle() -> None:
    assert TARGETED.kind is NotifyTarget
    assert TARGETED.is_toggle is False


def test_a_setting_defaulting_to_a_target_offers_every_member() -> None:
    # `SettingModeModal` renders one option per entry and reads a
    # label and a description off each, so an enum missing either
    # fails at the moment a player opens the modal.
    assert TARGETED.choices == tuple(NotifyTarget)


def test_a_target_round_trips_through_its_spec() -> None:
    for target in NotifyTarget:
        assert TARGETED.decode(SettingSpec.encode(target)) is target
