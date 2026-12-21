from __future__ import annotations
from typing import TYPE_CHECKING
import inspect

from bot.cogs.settings.commands import (
    SettingsCommands,
    ACCOUNTS_COG,
    PROFILE_COG,
    COG_NAME,
)
from bot.embeds import SettingsEmbed
from bot.ui import SettingsView
from bot.cogs.settings import setup
from bot.ui import (
    ProfileSection,
    ProfileEntry,
    ProfileView,
)
from database.repositories import SettingRepository

from .conftest import (
    FakeInteraction,
    build_switch,
    build_config,
    FakeUser,
    FakeBot,
    ANNOUNCE,
    MODE,
)

if TYPE_CHECKING:
    from database.types import AsyncSession


async def invoke(command, cog, interaction, **kwargs) -> None:
    """
    Run an app command's body, bypassing its checks.

    Calling the callback directly keeps a body test about the body,
    and sidesteps `@defer`.
    """
    await command.callback(cog, interaction, **kwargs)


# ── /settings ─────────────────────────────────────────────────────────────────

async def test_settings_renders_the_invokers_own_menu(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(SettingsCommands.settings, cog, interaction)

    embed = interaction.embed
    assert isinstance(embed, SettingsEmbed)
    assert f"<@{registered}>" in embed.description


async def test_settings_sends_the_menu_with_its_controls(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(SettingsCommands.settings, cog, interaction)

    assert isinstance(interaction.sent[0]["view"], SettingsView)


async def test_settings_takes_no_target(cog: SettingsCommands) -> None:
    # A player's settings are theirs alone. The guarantee is that
    # there is no parameter to aim at somebody else, rather than a
    # branch that refuses one — a branch would be one `or` away from
    # letting a player edit another's preferences.
    parameters = inspect.signature(
        SettingsCommands.settings.callback
    ).parameters

    assert list(parameters) == ["self", "interaction"]


async def test_settings_opens_on_the_general_page(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(SettingsCommands.settings, cog, interaction)

    assert "General Settings" in interaction.embed.description


async def test_settings_shows_what_the_player_has_changed(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    session:     AsyncSession,
    registered:  int,
) -> None:
    await SettingRepository(session).set_setting(registered, ANNOUNCE, False)

    await invoke(SettingsCommands.settings, cog, interaction)
    value = interaction.embed.fields[0].value

    assert f":toggle_off: **{ANNOUNCE.label}**" in value
    assert f":settings: **{MODE.label}**" in value


# ── Profile Section ───────────────────────────────────────────────────────────

async def test_the_cog_satisfies_the_profile_section_protocol(
    cog: SettingsCommands,
) -> None:
    assert isinstance(cog, ProfileSection)


async def test_the_profile_entry_is_an_option_on_your_own_profile(
    cog:  SettingsCommands,
    user: FakeUser,
) -> None:
    entry = cog.profile_entry(user.id, is_self=True)

    assert isinstance(entry, ProfileEntry)
    assert entry.label == "Settings"


async def test_the_profile_option_opens_the_menu_beside_the_profile(
    cog:  SettingsCommands,
    bot:  FakeBot,
    user: FakeUser,
    registered: int,
) -> None:
    """
    The pick arrives on an interaction nothing has deferred, and
    `show_page` only ever edits. An ephemeral deferral is what gives
    the menu a message of its own; a bare one would edit the profile
    the select sits on and the player would lose it.
    """
    # Not the shared `interaction` fixture, which arrives deferred as
    # `@defer` would leave it. A component carries no decorators.
    clicking = FakeInteraction(bot, user)
    entry    = cog.profile_entry(user.id, is_self=True)

    await entry.on_click(clicking)

    assert clicking.response.ephemeral is True
    assert len(clicking.sent) == 1


async def test_there_is_no_profile_entry_on_somebody_elses(
    cog:   SettingsCommands,
    other: FakeUser,
) -> None:
    # `ProfileSection` names this extension as the reason `is_self` is
    # passed at all, and this is that refusal: every control behind
    # the option writes.
    assert cog.profile_entry(other.id, is_self=False) is None


async def test_there_is_no_profile_entry_while_the_extension_is_off(
    bot:  FakeBot,
    user: FakeUser,
) -> None:
    cog = SettingsCommands(
        bot, build_switch(enabled=False), build_config(),
    )

    assert cog.profile_entry(user.id, is_self=True) is None


async def test_the_switch_is_read_live_rather_than_captured(
    cog:  SettingsCommands,
    user: FakeUser,
) -> None:
    # The admin panel flips `enabled` on the loaded config at runtime,
    # so a cog holding a copy taken in `__init__` would keep offering
    # the option after an operator switched the extension off.
    cog._config.enabled = False

    assert cog.profile_entry(user.id, is_self=True) is None


async def test_the_profile_hub_finds_the_option_by_cog_name(
    cog:  SettingsCommands,
    bot:  FakeBot,
    user: FakeUser,
) -> None:
    # The profile resolves a section through `get_cog` and never
    # imports this package, so the registered name is the whole of the
    # contract between them.
    bot.cogs[COG_NAME] = cog

    view = ProfileView(
        bot, target_id=user.id, is_self=True, sections=[COG_NAME],
    )

    select = view.children[0]

    assert [option.label for option in select.options] == ["Settings"]


async def test_the_profile_hub_renders_nothing_on_another_profile(
    cog:   SettingsCommands,
    bot:   FakeBot,
    other: FakeUser,
) -> None:
    bot.cogs[COG_NAME] = cog

    view = ProfileView(
        bot, target_id=other.id, is_self=False, sections=[COG_NAME],
    )

    assert view.is_empty


# ── Setup ─────────────────────────────────────────────────────────────────────

async def test_setup_registers_the_cog_against_its_config(
    bot: FakeBot,
) -> None:
    await setup(bot)

    added = bot.cogs_added
    assert len(added) == 1
    assert isinstance(added[0], SettingsCommands)
    assert added[0]._config is bot.app_config.discord.settings


async def test_the_extension_registers_no_context_menu() -> None:
    # A context menu is aimed at another player by definition and
    # every control here writes, so there is nothing for one to open.
    source = inspect.getsource(setup)

    assert "ContextMenu" not in source
    assert "add_command" not in source


# ── Controls ────────────────────────────────────────────────────────────

class FakeProfile:
    """Stands in for the profile cog, which Back resolves by name."""

    def __init__(self) -> None:
        self.opened: list[tuple] = []

    async def open_profile(self, interaction, target, *, is_self) -> None:
        self.opened.append((interaction, target, is_self))


class FakeAccounts:
    """Stands in for the accounts cog, which Delete Account hands off to."""

    def __init__(self) -> None:
        self.opened: list = []

    async def open_delete(self, interaction) -> None:
        self.opened.append(interaction)


async def test_back_reopens_the_viewers_own_profile(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    bot:         FakeBot,
) -> None:
    profile = FakeProfile()
    bot.cogs[PROFILE_COG] = profile

    await cog._back_to_profile(interaction)

    assert profile.opened == [(interaction, interaction.user, True)]


async def test_back_without_a_profile_loaded_leaves_the_menu(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
) -> None:
    # Back doing nothing is the whole cost of a profile that is not
    # loaded; failing the click would be worse.
    await cog._back_to_profile(interaction)

    assert interaction.sent == []


async def test_deleting_hands_off_to_the_accounts_extension(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
    bot:         FakeBot,
) -> None:
    # One confirmation, one set of embeds and one config switch, in the
    # extension that owns the account lifecycle. This cog only carries
    # the button.
    accounts = FakeAccounts()
    bot.cogs[ACCOUNTS_COG] = accounts

    await cog._delete_account(interaction)

    assert accounts.opened == [interaction]


async def test_deleting_without_accounts_loaded_answers_nothing(
    cog:         SettingsCommands,
    interaction: FakeInteraction,
) -> None:
    # There is nothing this extension could delete on its own, and a
    # refusal it invented would be a second answer to a question that
    # extension already answers.
    await cog._delete_account(interaction)

    assert interaction.sent == []
