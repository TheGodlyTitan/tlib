from __future__ import annotations

import pytest
from pydantic import ValidationError

from lib.enums import (
    SettingGroup,
    Setting,
)

from .conftest import (
    build_config,
    ANNOUNCE,
    SECOND,
    HIDDEN,
    FIRST,
    MODE,
)


# ── Pages ─────────────────────────────────────────────────────────────────────

def test_a_page_returns_its_settings_in_config_order() -> None:
    config = build_config(general=[ANNOUNCE.value, MODE.value])

    assert list(config.page(SettingGroup.GENERAL)) == [ANNOUNCE, MODE]


def test_an_unconfigured_page_is_empty() -> None:
    assert not build_config().page(SettingGroup.PROFILE)


def test_a_page_comes_from_the_settings_spec_not_the_list() -> None:
    # The list carries no grouping, so where a name sits in it decides
    # its order and nothing more. A setting always renders on the page
    # its own `SettingSpec` names.
    config = build_config(payments=[HIDDEN.value])

    assert config.page(SettingGroup.BINDER) == (HIDDEN,)
    assert not config.page(SettingGroup.PAYMENTS)


def test_shown_lists_only_the_pages_with_settings() -> None:
    config = build_config(draw=[FIRST.value])

    assert config.shown == (SettingGroup.GENERAL, SettingGroup.DRAW)


def test_shown_follows_the_enums_order_not_the_mappings() -> None:
    # Declaration order is menu order, so the YAML being written in a
    # different order must not reorder the navigation select.
    config = build_config(
        payments = [Setting.ACCEPT_PAYMENTS.value],
        draw     = [FIRST.value],
    )

    assert config.shown == (
        SettingGroup.GENERAL,
        SettingGroup.DRAW,
        SettingGroup.PAYMENTS,
    )


def test_visible_spans_every_page() -> None:
    config = build_config(draw=[FIRST.value, SECOND.value])

    assert config.visible == {MODE, ANNOUNCE, FIRST, SECOND}


def test_a_setting_on_no_page_is_not_visible() -> None:
    # What authorises a write, so a setting absent from the list is
    # one the service refuses even when a crafted interaction names it.
    assert HIDDEN not in build_config().visible


# ── Validation ────────────────────────────────────────────────────────────────

def test_a_setting_listed_twice_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_config(draw=[FIRST.value, FIRST.value])


def test_a_name_that_is_not_a_setting_is_rejected() -> None:
    with pytest.raises(ValidationError):
        build_config(draw=["draw_imges"])
