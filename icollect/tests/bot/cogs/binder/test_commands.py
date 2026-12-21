from __future__ import annotations
from typing import TYPE_CHECKING

from bot.cogs.binder import BinderCogConfig
from bot.cogs.binder.commands import (
    COG_NAME,
    BinderCommands,
)
from bot.ui import BinderMenuPage

if TYPE_CHECKING:
    from database.models import Player
    from .conftest import FakeBot, FakeInteraction


async def run(
    cog:         BinderCommands,
    interaction: FakeInteraction,
    **kwargs,
) -> None:
    """
    Run `/binder`'s body directly, bypassing its checks and `@defer`.

    What `tests/extensions/accounts/test_commands.py` does, and for
    the same reason: the cooldown, the account gate and the deferral are
    each another suite's or another decorator's behaviour, and the
    interaction arrives already deferred from the `interaction` fixture.
    """
    await BinderCommands.binder.callback(cog, interaction, **kwargs)


def heading(interaction: FakeInteraction) -> str:
    """The first line of the embed the interaction answered with."""
    return interaction.embed.description.splitlines()[0]


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_cog_registers_under_the_name_other_extensions_resolve() -> None:
    """
    The profile reaches this cog by name through `bot.get_cog`.

    A rename that missed `profile.yml` would drop the binder's button
    with no error anywhere, so the constant and the cog's registered
    name are pinned together.
    """
    assert COG_NAME == "binder"
    assert BinderCommands.__cog_name__ == COG_NAME


# ── Opening ───────────────────────────────────────────────────────────────────

async def test_binder_opens_the_front_page(
    cog,
    interaction: FakeInteraction,
    make_copy,
) -> None:
    """
    The front page states what the collection comes to, series by
    series, and one pick opens the copies underneath it.

    The table was the front page for one revision, which answered "what
    do I own" and nothing above it.
    """
    await make_copy("solo")

    await run(cog, interaction)

    assert isinstance(interaction.view._current_page(), BinderMenuPage)


async def test_the_command_takes_no_parameters(cog) -> None:
    """
    `series`, `expansion` and `card` are gone, along with the
    precedence the cog had to invent to tell them apart.

    Pinned on the command rather than on the cog, because the
    parameters Discord registers come from the callback's signature and
    nothing else reads them.
    """
    assert BinderCommands.binder.parameters == []


async def test_binder_reports_an_empty_collection(
    cog,
    interaction: FakeInteraction,
) -> None:
    """
    The one empty answer left. There is no ID to mistype and no scope
    to be empty, because the scope select offers only what is held.
    """
    await run(cog, interaction)

    assert "Empty Binder" in heading(interaction)
    assert interaction.view is None


# ── Profile entry ─────────────────────────────────────────────────────────────

def test_the_profile_option_appears_on_your_own_profile(
    cog,
    player: Player,
) -> None:
    entry = cog.profile_entry(player.id, is_self=True)

    assert entry is not None
    assert entry.label == "Binder"


def test_the_profile_option_opens_the_target_on_another_players_profile(
    cog,
    player: Player,
) -> None:
    """
    Every screen in a binder is a read, so the option is offered on
    somebody else's profile too, and it carries their ID rather than
    the viewer's.
    """
    entry = cog.profile_entry(player.id, is_self=False)

    assert entry is not None
    assert entry.on_click.keywords["target_id"] == player.id


def test_the_profile_option_is_absent_while_the_extension_is_off(
    bot:    FakeBot,
    player: Player,
) -> None:
    disabled = BinderCommands(bot, BinderCogConfig(enabled=False))

    assert disabled.profile_entry(player.id, is_self=True) is None


def test_the_switch_is_read_live_rather_than_captured(
    bot:    FakeBot,
    player: Player,
) -> None:
    """
    The admin panel flips `enabled` on the loaded config object.

    A cog that captured the value at construction would keep answering
    until the next restart.
    """
    config = BinderCogConfig(enabled=True)
    cog    = BinderCommands(bot, config)

    config.enabled = False

    assert cog.profile_entry(player.id, is_self=True) is None
