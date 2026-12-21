from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import (
    PlayMode,
    Setting,
)

from .conftest import (
    ANNOUNCE,
    HIDDEN,
    FIRST,
    MODE,
)

if TYPE_CHECKING:
    from api.settings import SettingsService


# ── Reading ───────────────────────────────────────────────────────────────────

async def test_a_new_player_reads_every_default(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.load(registered)

    assert set(values.values) == set(Setting)
    assert values.is_enabled(ANNOUNCE) is True
    assert values.value(MODE) is PlayMode.DYNAMIC


async def test_the_snapshot_carries_the_player_it_was_loaded_for(
    service:    SettingsService,
    registered: int,
) -> None:
    # The view writes against this rather than the clicking user, so a
    # snapshot that lost its owner would write somebody else's rows.
    values = await service.load(registered)

    assert values.player_id == registered


# ── Toggling ──────────────────────────────────────────────────────────────────

async def test_a_toggle_inverts_one_setting(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.toggle(registered, ANNOUNCE)

    assert values.is_enabled(ANNOUNCE) is False


async def test_toggling_twice_returns_to_the_default(
    service:    SettingsService,
    registered: int,
) -> None:
    await service.toggle(registered, ANNOUNCE)
    values = await service.toggle(registered, ANNOUNCE)

    assert values.is_enabled(ANNOUNCE) is True


async def test_a_toggle_leaves_every_other_setting_alone(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.toggle(registered, ANNOUNCE)

    assert values.value(MODE) is PlayMode.DYNAMIC


async def test_a_toggle_reads_the_rows_not_the_callers_snapshot(
    service:    SettingsService,
    registered: int,
) -> None:
    # A view lives for three minutes while a player reads. The current
    # value is read inside the call, so a page left open cannot write a
    # value based on what it showed when it opened.
    stale = await service.load(registered)
    await service.toggle(registered, ANNOUNCE)

    values = await service.toggle(registered, ANNOUNCE)

    assert stale.is_enabled(ANNOUNCE) is True
    assert values.is_enabled(ANNOUNCE) is True


async def test_a_setting_that_is_not_a_toggle_cannot_be_flipped(
    service:    SettingsService,
    registered: int,
) -> None:
    # There is no inverse of "mobile". The view sends a mode to the
    # modal instead, so reaching here means a crafted interaction.
    values = await service.toggle(registered, MODE)

    assert values.value(MODE) is PlayMode.DYNAMIC


# ── Setting A Value ───────────────────────────────────────────────────────────

async def test_a_chosen_mode_is_written(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.set_value(registered, MODE, PlayMode.MOBILE)

    assert values.value(MODE) is PlayMode.MOBILE


async def test_a_mode_can_be_set_back_to_its_default(
    service:    SettingsService,
    registered: int,
) -> None:
    # The row stays, which is what protects the choice from a retuned
    # default later. What the player sees is the value either way.
    await service.set_value(registered, MODE, PlayMode.PC)
    values = await service.set_value(registered, MODE, PlayMode.DYNAMIC)

    assert values.value(MODE) is PlayMode.DYNAMIC


async def test_setting_a_mode_leaves_the_toggles_alone(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.set_value(registered, MODE, PlayMode.PC)

    assert values.is_enabled(ANNOUNCE) is True


async def test_a_value_of_the_wrong_type_is_refused(
    service:    SettingsService,
    registered: int,
) -> None:
    # A mode written to a toggle would encode to a slug and read back
    # as off. The repository raises on one; the service refuses it
    # quietly, because the only way to submit one is a crafted
    # interaction and a player has nothing to read.
    values = await service.set_value(registered, ANNOUNCE, PlayMode.PC)

    assert values.is_enabled(ANNOUNCE) is True


# ── Authorisation ─────────────────────────────────────────────────────────────

async def test_a_setting_on_no_page_cannot_be_toggled(
    service:    SettingsService,
    registered: int,
) -> None:
    # A change arrives as a value Discord sent back, and a crafted
    # interaction can carry any member of the enum. The select only
    # ever offers what config lists, so this is the other case.
    values = await service.toggle(registered, HIDDEN)

    assert values.is_enabled(HIDDEN) is HIDDEN.default


async def test_a_setting_on_no_page_cannot_be_given_a_value(
    make_service,
    registered: int,
) -> None:
    # The same rule on the modal's path. A mode listed nowhere is one
    # whose feature is not built, so writing it would store a choice
    # nothing will ever read.
    service = make_service(general=[ANNOUNCE.value])
    values  = await service.set_value(registered, MODE, PlayMode.PC)

    assert values.value(MODE) is PlayMode.DYNAMIC


async def test_a_setting_becomes_changeable_when_a_page_lists_it(
    make_service,
    registered: int,
) -> None:
    # Which settings are writable is config's answer and nothing is
    # baked in, so listing one is the whole of shipping it.
    service = make_service(profile=[HIDDEN.value])
    values  = await service.toggle(registered, HIDDEN)

    assert values.is_enabled(HIDDEN) is not HIDDEN.default


async def test_a_feature_page_setting_is_changeable_once_listed(
    make_service,
    registered: int,
) -> None:
    service = make_service(draw=[FIRST.value])
    values  = await service.toggle(registered, FIRST)

    assert values.is_enabled(FIRST) is False


# ── Reading A Toggle Off The Snapshot ─────────────────────────────────────────

async def test_a_snapshot_refuses_to_read_a_choice_as_a_toggle(
    service:    SettingsService,
    registered: int,
) -> None:
    """
    A choice has no on or off, and `off` is the one that would lie.

    Truthiness would read every `NotifyTarget` as on, including the
    member whose whole job is to say the player wants nothing. Both
    callers sit inside `if spec.is_toggle:` already, so raising costs
    them nothing and catches the next one that does not.
    """
    values = await service.load(registered)

    with pytest.raises(ValueError):
        values.is_enabled(Setting.LEVEL_UP_MESSAGES)


async def test_a_snapshot_still_reads_a_toggle(
    service:    SettingsService,
    registered: int,
) -> None:
    values = await service.load(registered)

    assert values.is_enabled(ANNOUNCE) is True
