from __future__ import annotations

from zoneinfo import ZoneInfo
from typing import TYPE_CHECKING
import contextlib

from discord import ButtonStyle

import pytest_asyncio
import pytest

from bot.ui import (
    SettingsView,
    SettingsPage,
)
from api.settings import SettingsService
from bot.ui import (
    SettingChangeSelect,
    SettingsPageSelect,
    SettingModeModal,
    CallbackButton,
    PAGE_LABELS,
)
from bot.ui.modals.timezone import TimezoneModal
from bot.errors import TimezoneRefused
from bot.ui.config import UIConfig, TimezoneOption
from lib.enums import (
    SettingGroup,
    PlayMode,
    Setting,
)

from .conftest import (
    FakeInteraction,
    ZONE_GENERAL,
    ANNOUNCE,
    SECOND,
    HIDDEN,
    FIRST,
    MODE,
    ZONE,
)

if TYPE_CHECKING:
    from lib.enums import SettingChoice
    from api.settings import SettingsAPIConfig
    from bot.cogs.settings import SettingsCogConfig
    from .conftest import FakeBot, FakeUser


def items(view: SettingsView) -> list:
    """
    The components the current page puts on screen.

    Built from the page rather than read off `view.children`, which
    is empty until a render: `show_page` is what adds them, and most
    of these cases never send a message.
    """
    return view._current_page().build_items()


def embed_of(view: SettingsView):
    """The embed the current page renders."""
    return view._current_page().build_embed()


def select_of(view: SettingsView) -> SettingChangeSelect:
    """
    The view's one settings select.

    Reached by type rather than by index: the page drops the select
    on an empty page, so a positional read would silently pick up the
    navigation select instead.
    """
    found = [
        item for item in items(view)
        if isinstance(item, SettingChangeSelect)
    ]
    assert len(found) == 1, f"expected one select, got {len(found)}"
    return found[0]


def page_selects(view: SettingsView) -> list[SettingsPageSelect]:
    """The view's navigation select, as a list so absence is assertable."""
    return [
        item for item in items(view)
        if isinstance(item, SettingsPageSelect)
    ]


def control_buttons(view: SettingsView) -> list[CallbackButton]:
    """The view's Back and Delete Account buttons, in the order added."""
    return [
        item for item in items(view)
        if isinstance(item, CallbackButton)
    ]


async def noop(interaction: FakeInteraction) -> None:
    """A control callback for a test that is not about where it goes."""


def recorder(into: list):
    """A control callback that records the interaction it was handed."""
    async def record(interaction: FakeInteraction) -> None:
        into.append(interaction)
    return record


def states(view: SettingsView) -> dict[str, bool]:
    """
    Each toggle option's label mapped to whether its icon reads as on.

    The icon is what a player sees, so the assertions read it rather
    than the snapshot the view holds — a view rendering a stale icon
    over correct state is the failure worth catching.

    A setting that is not a toggle has no on or off to report and is
    left out; `descriptions` is what reads its value.
    """
    return {
        option.label: str(option.emoji) == ":toggle_on:"
        for option in select_of(view).options
        if str(option.emoji) in (":toggle_on:", ":toggle_off:")
    }


def descriptions(view: SettingsView) -> dict[str, str]:
    """Each option's label mapped to its description."""
    return {
        option.label: option.description
        for option in select_of(view).options
    }


async def pick(
    view:        SettingsView,
    interaction: FakeInteraction,
    setting:     Setting,
) -> None:
    """
    Pick one setting in the select and submit, as Discord would.

    `ui.Select.values` is populated from the payload, so the test sets
    the underlying attribute and calls the real callback — the same
    path a click takes.
    """
    select = select_of(view)
    select._values = [setting.value]
    await select.callback(interaction)


async def submit(
    modal:       SettingModeModal,
    interaction: FakeInteraction,
    mode:        SettingChoice,
) -> None:
    """Choose a value in the modal's select and submit it."""
    modal._choice.component._values = [mode.value]
    await modal.on_submit(interaction)


def factory_for(service: SettingsService):
    """
    The factory a view holds, over one service.

    `service_factory` in the conftest wraps the service built on the
    `config` fixture, which authorises only what that config lists. A
    test on another config needs its view and its service built on the
    same one, or every write is refused as hidden.
    """
    @contextlib.asynccontextmanager
    async def factory():
        yield service
    return factory


def build_view(
    service_factory,
    bot:    FakeBot,
    config: SettingsCogConfig,
    values,
    user:   FakeUser,
    **kwargs,
) -> SettingsView:
    """A view over the given config, with inert control callbacks."""
    return SettingsView(
        service_factory, bot.icons, config, values, user, noop, noop,
        **kwargs,
    )


@pytest.fixture
def clicked() -> list:
    """What the view's control buttons handed back, one entry per click."""
    return []


@pytest_asyncio.fixture
async def values(service: SettingsService, registered: int):
    """A registered player's settings, all at their defaults."""
    return await service.load(registered)


@pytest_asyncio.fixture
async def view(
    service_factory,
    bot:     FakeBot,
    config:  SettingsCogConfig,
    values,
    user:    FakeUser,
    clicked: list,
) -> SettingsView:
    """A view on the general page, for a registered player at defaults."""
    return SettingsView(
        service_factory,
        bot.icons,
        config,
        values,
        user,
        recorder(clicked),
        recorder(clicked),
    )


@pytest_asyncio.fixture
async def paged(
    make_service,
    bot:        FakeBot,
    both_pages: SettingsCogConfig,
    values,
    user:       FakeUser,
) -> SettingsView:
    """A view whose config populates the general page and the draw page."""
    service = make_service(draw=[FIRST.value, SECOND.value])
    return build_view(
        factory_for(service), bot, both_pages, values, user,
    )


# ── Rendering ─────────────────────────────────────────────────────────────────

async def test_the_page_shows_the_settings_config_lists(
    view: SettingsView,
) -> None:
    assert [o.label for o in select_of(view).options] == [
        MODE.label,
        ANNOUNCE.label,
    ]


async def test_a_setting_on_no_page_is_not_offered(
    view: SettingsView,
) -> None:
    assert HIDDEN.label not in descriptions(view)


async def test_every_toggle_opens_on_its_default(
    view: SettingsView,
) -> None:
    assert states(view) == {ANNOUNCE.label: True}


async def test_no_option_opens_preselected(
    view: SettingsView,
) -> None:
    # A pre-selected option would show a change as still pending after
    # it had been applied, and picking it again would undo it.
    assert not any(option.default for option in select_of(view).options)


async def test_the_select_takes_one_setting_at_a_time(
    view: SettingsView,
) -> None:
    # A page can mix a toggle with a setting that has to open a modal,
    # and there is no one gesture that finishes both.
    select = select_of(view)

    assert (select.min_values, select.max_values) == (1, 1)


async def test_a_mode_option_states_its_current_value(
    view: SettingsView,
) -> None:
    # A mode has no on or off to show as an icon, so the option says
    # which mode it is — the one thing a player picking it needs.
    assert descriptions(view)[MODE.label] == "Currently: Dynamic"


async def test_the_embed_lists_the_same_settings_as_the_select(
    view: SettingsView,
) -> None:
    # The embed is the state and the select is the control, so the two
    # disagreeing is the bug this notices.
    value = embed_of(view).fields[0].value

    assert MODE.label in value
    assert ANNOUNCE.label in value
    assert HIDDEN.label not in value


async def test_the_embed_shows_a_modes_value_rather_than_a_toggle(
    view: SettingsView,
) -> None:
    # Rendering a mode with a toggle icon would report `MOBILE` as on.
    value = embed_of(view).fields[0].value

    assert f":settings: **{MODE.label}** — `Dynamic`" in value
    assert f":toggle_on: **{ANNOUNCE.label}**" in value


# ── Toggling ──────────────────────────────────────────────────────────────────

async def test_picking_a_toggle_flips_its_icon(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(view, interaction, ANNOUNCE)

    assert states(view) == {ANNOUNCE.label: False}


async def test_a_toggle_persists_to_the_rows(
    view:        SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    await pick(view, interaction, ANNOUNCE)
    values = await service.load(registered)

    assert values.is_enabled(ANNOUNCE) is False


async def test_a_toggle_redraws_in_place(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(view, interaction, ANNOUNCE)

    assert interaction.latest["view"] is view
    assert ANNOUNCE.label in interaction.latest["embed"].fields[0].value


async def test_picking_a_toggle_sends_no_modal(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(view, interaction, ANNOUNCE)

    assert interaction.modals == []


async def test_a_crafted_value_is_dropped_rather_than_raising(
    view:        SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    # Discord sends back whatever the client submitted. A value that is
    # not a member cannot build a `Setting`, so the select drops it and
    # answers the click rather than writing anything.
    select = select_of(view)
    select._values = ["not_a_setting"]
    await select.callback(interaction)

    values = await service.load(registered)

    assert values.is_enabled(ANNOUNCE) is True
    assert interaction.response.deferred


# ── The Mode Modal ────────────────────────────────────────────────────────────

async def test_picking_a_mode_setting_opens_the_modal(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(view, interaction, MODE)

    assert isinstance(interaction.modal, SettingModeModal)


async def test_picking_a_mode_setting_writes_nothing_on_its_own(
    view:        SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    # A dismissed modal has to leave the setting alone, which is the
    # reason a mode does not write the way a toggle does.
    await pick(view, interaction, MODE)
    values = await service.load(registered)

    assert values.value(MODE) is PlayMode.DYNAMIC
    assert interaction.sent == []


async def test_the_modal_offers_every_mode_with_the_current_one_marked(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(view, interaction, MODE)
    options = interaction.modal._choice.component.options

    assert [option.value for option in options] == [
        mode.value for mode in PlayMode
    ]
    assert [o.value for o in options if o.default] == [PlayMode.DYNAMIC.value]


async def test_submitting_the_modal_writes_the_chosen_mode(
    view:        SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    await pick(view, interaction, MODE)
    await submit(interaction.modal, interaction, PlayMode.MOBILE)

    values = await service.load(registered)

    assert values.value(MODE) is PlayMode.MOBILE


async def test_submitting_the_modal_redraws_the_menu(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    # A modal opened from a component carries the message it came from,
    # so the submission edits the menu rather than sending a new one.
    await pick(view, interaction, MODE)
    await submit(interaction.modal, interaction, PlayMode.PC)

    assert interaction.latest["view"] is view
    assert descriptions(view)[MODE.label] == "Currently: PC"


async def test_a_crafted_mode_is_dropped_rather_than_raising(
    view:        SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    await pick(view, interaction, MODE)
    modal = interaction.modal
    modal._choice.component._values = ["tablet"]
    await modal.on_submit(interaction)

    values = await service.load(registered)

    assert values.value(MODE) is PlayMode.DYNAMIC


# ── Pages ─────────────────────────────────────────────────────────────────────

async def test_one_configured_page_carries_no_navigation_select(
    view: SettingsView,
) -> None:
    # A select whose only option is the page you are on does nothing.
    assert page_selects(view) == []


async def test_two_configured_pages_carry_a_navigation_select(
    paged: SettingsView,
) -> None:
    labels = [option.label for option in page_selects(paged)[0].options]

    assert labels == ["General Settings", "Draw Settings"]


async def test_the_navigation_select_sits_below_the_settings_select(
    paged: SettingsView,
) -> None:
    assert select_of(paged).row < page_selects(paged)[0].row


async def test_the_current_page_is_the_selected_option(
    paged: SettingsView,
) -> None:
    # The select reads as where you are, not only as where you could go.
    options = page_selects(paged)[0].options

    assert [o.label for o in options if o.default] == ["General Settings"]


async def test_switching_page_shows_that_pages_settings(
    paged:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    await paged.go_page(interaction, SettingGroup.DRAW)

    assert states(paged) == {FIRST.label: True, SECOND.label: True}


async def test_switching_page_moves_the_selected_option(
    paged:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    await paged.go_page(interaction, SettingGroup.DRAW)
    options = page_selects(paged)[0].options

    assert [o.label for o in options if o.default] == ["Draw Settings"]


async def test_a_toggle_on_a_feature_page_writes_to_that_setting(
    paged:       SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    await paged.go_page(interaction, SettingGroup.DRAW)
    await pick(paged, interaction, FIRST)

    values = await service.load(registered)

    assert values.is_enabled(FIRST) is False
    assert values.is_enabled(SECOND) is True


async def test_switching_page_keeps_the_controls_in_place(
    paged:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    await paged.go_page(interaction, SettingGroup.DRAW)

    labels = [button.label for button in control_buttons(paged)]

    assert labels == ["Back", "Delete Account"]


def test_every_page_carries_a_label_and_an_icon() -> None:
    # A group missing from either table is a `KeyError` on the
    # navigation select rather than a page that renders without one.
    assert set(PAGE_LABELS) == set(SettingGroup)
    assert set(SettingsPageSelect.PAGE_ICONS) == set(SettingGroup)


async def test_a_crafted_page_falls_back_to_the_one_on_screen(
    paged:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    nav = page_selects(paged)[0]
    nav._values = ["not_a_page"]
    await nav.callback(interaction)

    assert states(paged) == {ANNOUNCE.label: True}


async def test_an_empty_page_carries_no_select(
    service_factory,
    bot:    FakeBot,
    config: SettingsCogConfig,
    values,
    user:   FakeUser,
) -> None:
    # Discord rejects a select with no options, so an empty page has to
    # render as no select rather than an empty one. The navigation
    # select cannot reach one, so this is the guard rather than the
    # case. The way out of the page is not a control it earns, so Back
    # and Delete Account stay.
    view = build_view(
        service_factory, bot, config, values, user,
        group = SettingGroup.PROFILE,
    )

    # Compared by label rather than by identity: a page is built
    # fresh on every call, so two reads are two sets of objects.
    assert [item.label for item in items(view)] == [
        "Back",
        "Delete Account",
    ]
    assert "Nothing to change" in embed_of(view).fields[0].name


# ── The Navigation Note ───────────────────────────────────────────────────────

async def test_the_embed_points_at_the_navigation_select(
    paged: SettingsView,
) -> None:
    names = [field.name for field in embed_of(paged).fields]

    assert "More Settings" in names


async def test_the_note_is_absent_without_a_navigation_select(
    view: SettingsView,
) -> None:
    # A note describing a control that is not on screen is worse than
    # no note.
    names = [field.name for field in embed_of(view).fields]

    assert "More Settings" not in names


# ── Controls ──────────────────────────────────────────────────────────────────

async def test_the_menu_carries_back_and_delete(
    view: SettingsView,
) -> None:
    labels = [button.label for button in control_buttons(view)]

    assert labels == ["Back", "Delete Account"]


async def test_the_controls_share_their_own_row(
    view: SettingsView,
) -> None:
    # Below the navigation select that comes and goes, so neither way
    # out of the menu moves when a page is added or emptied.
    rows = {button.row for button in control_buttons(view)}

    assert rows == {SettingsPage.CONTROL_ROW}


async def test_deleting_is_the_only_danger_styled_control(
    view: SettingsView,
) -> None:
    danger = [
        button.label for button in control_buttons(view)
        if button.style is ButtonStyle.danger
    ]

    assert danger == ["Delete Account"]


async def test_back_hands_the_click_on(
    view:        SettingsView,
    interaction: FakeInteraction,
    clicked:     list,
) -> None:
    back, _ = control_buttons(view)

    await back.callback(interaction)

    assert clicked == [interaction]


async def test_delete_hands_the_click_on(
    view:        SettingsView,
    interaction: FakeInteraction,
    clicked:     list,
) -> None:
    # The view knows nothing about deleting an account; it carries the
    # button and hands the click to the cog that does.
    _, delete = control_buttons(view)

    await delete.callback(interaction)

    assert clicked == [interaction]


async def test_a_change_leaves_the_controls_in_place(
    view:        SettingsView,
    interaction: FakeInteraction,
) -> None:
    # `_rebuild` runs on every redraw, so a lost button would only show
    # up after one.
    await pick(view, interaction, ANNOUNCE)

    labels = [button.label for button in control_buttons(view)]

    assert labels == ["Back", "Delete Account"]


# ── The Timezone Modal ────────────────────────────────────────────────────────

# The timezone setting takes the same path Play Mode does: picking it
# opens `TimezoneModal` (when ui_config is provided), and submitting writes.
# What is worth pinning here is only what having a *second* choice setting
# changed — that the modal's accepted values are the setting's own, where they
# used to be every `PlayMode`.

@pytest.fixture
def timezone_ui_config() -> UIConfig:
    """A UIConfig with timezone options for testing."""
    return UIConfig(
        timezones=[
            TimezoneOption(label="UTC-05:00 — Eastern", value="America/New_York"),
            TimezoneOption(label="UTC±00:00 — UTC", value="Etc/UTC"),
            TimezoneOption(label="UTC+09:00 — Japan", value="Asia/Tokyo"),
        ]
    )


@pytest_asyncio.fixture
async def zoned(
    make_service,
    bot:       FakeBot,
    zone_page: SettingsAPIConfig,
    values,
    user:      FakeUser,
    timezone_ui_config: UIConfig,
) -> SettingsView:
    """A view whose general page also offers the timezone setting."""
    service = make_service(general=ZONE_GENERAL)
    return build_view(
        factory_for(service), bot, zone_page, values, user,
        ui_config=timezone_ui_config,
    )


async def test_picking_the_timezone_opens_the_modal(
    zoned:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(zoned, interaction, ZONE)

    assert isinstance(interaction.modal, TimezoneModal)


async def test_the_modal_offers_every_zone_with_the_current_one_marked(
    zoned:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    await pick(zoned, interaction, ZONE)
    options = interaction.modal._build_options()

    assert [option.value for option in options] == [
        tz.value for tz in interaction.modal._ui_config.timezones
    ]
    assert [o.value for o in options if o.default] == [ZoneInfo("Etc/UTC").key]


async def test_submitting_the_modal_writes_the_chosen_zone(
    zoned:       SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    await pick(zoned, interaction, ZONE)

    # For TimezoneModal, we need to set the text input value
    from discord import ui as discord_ui
    for child in interaction.modal.children:
        if isinstance(child, discord_ui.Select):
            child._values = ["Asia/Tokyo"]
        else:
            child._value = ""

    await interaction.modal.on_submit(interaction)

    values = await service.load(registered)

    assert values.value(ZONE) is ZoneInfo("Asia/Tokyo")


async def test_submitting_with_text_input_writes_the_typed_zone(
    zoned:       SettingsView,
    interaction: FakeInteraction,
    service:     SettingsService,
    registered:  int,
) -> None:
    """Test that typing a timezone key works."""
    await pick(zoned, interaction, ZONE)

    from discord import ui as discord_ui
    for child in interaction.modal.children:
        if isinstance(child, discord_ui.Select):
            child._values = []
        else:
            child._value = "Asia/Kolkata"

    await interaction.modal.on_submit(interaction)

    values = await service.load(registered)

    assert values.value(ZONE) is ZoneInfo("Asia/Kolkata")


async def test_modal_refuses_both_inputs_filled(
    zoned:       SettingsView,
    interaction: FakeInteraction,
) -> None:
    """Test that filling both inputs raises TimezoneRefused."""
    await pick(zoned, interaction, ZONE)

    from discord import ui as discord_ui
    for child in interaction.modal.children:
        if isinstance(child, discord_ui.Select):
            child._values = ["Asia/Tokyo"]
        else:
            child._value = "Europe/London"

    with pytest.raises(TimezoneRefused):
        await interaction.modal.on_submit(interaction)
