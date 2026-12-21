"""
TimezoneModal submission scenarios.

Tests the four-way validation logic:
1. Both empty → no-op (defer, nothing written)
2. Select filled → use select value
3. Text filled → validate and use typed key
4. Both filled → refuse

Plus validation of invalid IANA keys.
"""
from __future__ import annotations

from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio

from bot.ui.modals.timezone import TimezoneModal
from bot.errors import TimezoneRefused
from bot.ui.config import UIConfig, TimezoneOption


# ── Test Fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture
def ui_config() -> UIConfig:
    """A UIConfig with 3 timezone options for testing."""
    return UIConfig(
        timezones=[
            TimezoneOption(
                label="UTC-05:00 — Eastern",
                value="America/New_York",
            ),
            TimezoneOption(
                label="UTC±00:00 — UTC",
                value="Etc/UTC",
            ),
            TimezoneOption(
                label="UTC+09:00 — Japan",
                value="Asia/Tokyo",
            ),
        ]
    )


@pytest.fixture
def current_zone() -> ZoneInfo:
    """The current timezone for testing."""
    return ZoneInfo("America/New_York")


@pytest_asyncio.fixture
async def modal(ui_config: UIConfig, current_zone: ZoneInfo) -> TimezoneModal:
    """A TimezoneModal with a no-op submit callback."""
    async def noop(interaction, setting, choice):
        pass
    return TimezoneModal(ui_config, current_zone, noop)


# ── Fake Interaction ───────────────────────────────────────────────────────────

class FakeResponse:
    """Records whether the interaction was acknowledged."""

    def __init__(self) -> None:
        self.deferred = False

    async def defer(self) -> None:
        self.deferred = True


class FakeInteraction:
    """A minimal stand-in for discord.Interaction."""

    def __init__(self) -> None:
        self.response = FakeResponse()
        self.data: dict = {}


# ── Tests for All Four Scenarios ───────────────────────────────────────────────

async def test_both_empty_defers_with_no_write(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    Case 1: Both inputs empty → defer and write nothing (no-op).
    """
    from discord import ui as discord_ui

    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    # Set both inputs to empty
    for child in modal.children:
        if isinstance(child, discord_ui.Select):
            child._values = []
        else:  # TextInput
            child._value = ""

    interaction = FakeInteraction()
    await modal.on_submit(interaction)

    assert interaction.response.deferred
    assert written == []


async def test_select_filled_uses_select_value(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    Case 2: Select filled → use the select value.
    """
    from discord import ui as discord_ui
    from lib.enums import Setting

    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    # Set select to pick Tokyo, text empty
    for child in modal.children:
        if isinstance(child, discord_ui.Select):
            child._values = ["Asia/Tokyo"]
        else:  # TextInput
            child._value = ""

    interaction = FakeInteraction()
    await modal.on_submit(interaction)

    assert written == [(Setting.ACCOUNT_TIMEZONE, ZoneInfo("Asia/Tokyo"))]


async def test_text_filled_with_valid_key_uses_typed_key(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    Case 3: Text filled → validate and use the typed IANA key.
    """
    from lib.enums import Setting

    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    # Set select empty, text to a valid key
    for child in modal.children:
        if hasattr(child, '_values'):  # Select
            child._values = []
        else:  # TextInput
            child._value = "Asia/Kolkata"

    interaction = FakeInteraction()
    await modal.on_submit(interaction)

    assert written == [(Setting.ACCOUNT_TIMEZONE, ZoneInfo("Asia/Kolkata"))]


async def test_text_filled_with_whitespace_strips_before_validation(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    Whitespace should be stripped from text input.
    """
    from lib.enums import Setting

    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    for child in modal.children:
        if hasattr(child, '_values'):
            child._values = []
        else:
            child._value = "  Asia/Singapore  "

    interaction = FakeInteraction()
    await modal.on_submit(interaction)

    assert written == [(Setting.ACCOUNT_TIMEZONE, ZoneInfo("Asia/Singapore"))]


async def test_both_filled_raises_TimezoneRefused(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    Case 4: Both filled → refuse with TimezoneRefused.
    """
    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    for child in modal.children:
        if hasattr(child, '_values'):  # Select
            child._values = ["Asia/Tokyo"]
        elif hasattr(child, 'value'):  # TextInput
            child._value = "Asia/Kolkata"

    interaction = FakeInteraction()

    with pytest.raises(TimezoneRefused) as exc_info:
        await modal.on_submit(interaction)

    assert "both" in str(exc_info.value.reason).lower()
    assert written == []


# ── Tests for Invalid Keys ───────────────────────────────────────────────────────

async def test_invalid_text_key_raises_TimezoneRefused(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    An invalid IANA key in the text input should raise TimezoneRefused.
    """
    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    for child in modal.children:
        if hasattr(child, '_values'):
            child._values = []
        elif hasattr(child, 'value'):
            child._value = "Asia/Kolkatta"  # Misspelled

    interaction = FakeInteraction()

    with pytest.raises(TimezoneRefused) as exc_info:
        await modal.on_submit(interaction)

    assert "not a valid IANA timezone key" in str(exc_info.value.reason)
    assert written == []


async def test_case_sensitive_text_key_raises_TimezoneRefused(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    IANA keys are case-sensitive. Wrong case should be refused.
    """
    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    for child in modal.children:
        if hasattr(child, '_values'):
            child._values = []
        elif hasattr(child, 'value'):
            child._value = "asia/tokyo"  # Wrong case

    interaction = FakeInteraction()

    with pytest.raises(TimezoneRefused):
        await modal.on_submit(interaction)

    assert written == []


async def test_invalid_select_value_defers(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """
    An invalid value in the select should defer (handled by the select callback).
    This tests the _on_select_callback method.
    """
    written: list = []

    async def on_submit(interaction, setting, choice):
        written.append((setting, choice))

    modal = TimezoneModal(ui_config, current_zone, on_submit)

    # Find the select and set an invalid value
    select = None
    for child in modal.children:
        if hasattr(child, '_values'):
            select = child
            break

    if select:
        select._values = ["Invalid/Timezone"]

    interaction = FakeInteraction()

    # This should not raise, but defer
    await modal._on_select_callback(interaction)

    # The callback defers on invalid values
    assert interaction.response.deferred
    assert written == []


# ── Modal Construction Tests ───────────────────────────────────────────────────

def test_modal_has_two_children(ui_config: UIConfig, current_zone: ZoneInfo) -> None:
    """The modal should have both a Select and a TextInput."""
    async def noop(interaction, setting, choice):
        pass
    modal = TimezoneModal(ui_config, current_zone, noop)

    children = list(modal.children)
    assert len(children) == 2

    # One should be a Select, one should be a TextInput
    from discord import ui as discord_ui
    has_select = any(isinstance(c, discord_ui.Select) for c in children)
    has_text_input = any(isinstance(c, discord_ui.TextInput) for c in children)

    assert has_select
    assert has_text_input


def test_select_options_match_config(
    ui_config: UIConfig,
    current_zone: ZoneInfo,
) -> None:
    """The select should have options matching the config."""
    async def noop(interaction, setting, choice):
        pass
    modal = TimezoneModal(ui_config, current_zone, noop)

    from discord import ui as discord_ui
    select = next((c for c in modal.children if isinstance(c, discord_ui.Select)), None)
    assert select is not None

    option_values = [opt.value for opt in select.options]
    expected = [tz.value for tz in ui_config.timezones]
    assert option_values == expected


def test_current_zone_is_marked_default(
    ui_config: UIConfig,
) -> None:
    """The current zone should be marked as default if it's in the options."""
    current = ZoneInfo("Etc/UTC")  # One of the options

    async def noop(interaction, setting, choice):
        pass
    modal = TimezoneModal(ui_config, current, noop)

    from discord import ui as discord_ui
    select = next((c for c in modal.children if isinstance(c, discord_ui.Select)), None)
    assert select is not None

    # Etc/UTC should be default
    defaults = {opt.value: opt.default for opt in select.options}
    assert defaults.get("Etc/UTC") is True


def test_current_zone_not_in_options_is_not_default(
    ui_config: UIConfig,
) -> None:
    """A zone not in the options should not be marked as default."""
    current_zone = ZoneInfo("Asia/Kathmandu")  # Not in options
    async def noop(interaction, setting, choice):
        pass
    modal = TimezoneModal(ui_config, current_zone, noop)

    from discord import ui as discord_ui
    select = next((c for c in modal.children if isinstance(c, discord_ui.Select)), None)
    assert select is not None

    # No option should be default (none match the current)
    assert not any(opt.default for opt in select.options)