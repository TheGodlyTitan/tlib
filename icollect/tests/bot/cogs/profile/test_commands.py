from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import (
    ProfileUnavailableEmbed,
    ProfileEmbed,
)
from bot.cogs.profile.commands import ProfileCommands
from lib.enums import Currency
from database.repositories import BalanceRepository

from .conftest import (
    build_achievements_config,
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.types import AsyncSession
    from database.models import CardCopy
    from api.accounts import AccountService


async def invoke(command, cog, interaction, **kwargs) -> None:
    """
    Run an app command's body, bypassing its checks.

    The checks are exercised on their own against the context menu in
    `test_context_menu.py`, which is the entry point they are easy to
    get wrong on. Calling the callback directly keeps a body test about
    the body, and sidesteps `@defer`.
    """
    await command.callback(cog, interaction, **kwargs)


# ── /me ───────────────────────────────────────────────────────────────────────

async def test_me_renders_the_invokers_own_profile(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(ProfileCommands.me, cog, interaction)

    embed = interaction.embed
    assert isinstance(embed, ProfileEmbed)
    assert f"<@{registered}>" in embed.description


async def test_me_renders_the_self_heading(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(ProfileCommands.me, cog, interaction)

    assert "Your Profile" in interaction.embed.description


# ── /profile ──────────────────────────────────────────────────────────────────

async def test_profile_defaults_to_the_invoker_when_no_user_is_given(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(ProfileCommands.profile, cog, interaction, user=None)

    embed = interaction.embed
    assert isinstance(embed, ProfileEmbed)
    assert "Your Profile" in embed.description


async def test_profile_renders_the_named_player_instead_of_the_invoker(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    registered:  int,
    other:       FakeUser,
) -> None:
    await accounts.register(other.id, {})

    await invoke(ProfileCommands.profile, cog, interaction, user=other)

    embed = interaction.embed
    assert f"<@{other.id}>" in embed.description
    assert "Your Profile" not in embed.description


async def test_profile_answers_for_a_player_with_no_account(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
    other:       FakeUser,
) -> None:
    """
    An unregistered target is an answer, not a refusal.

    The invoker passed every check, so nothing was wrong with the
    command. What is missing belongs to the target, and the embed says
    so rather than the interaction erroring.
    """
    await invoke(ProfileCommands.profile, cog, interaction, user=other)

    assert isinstance(interaction.embed, ProfileUnavailableEmbed)


async def test_profile_answers_a_banned_target_exactly_as_an_unknown_one(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    registered:  int,
    other:       FakeUser,
) -> None:
    """
    Nothing a player can run tells them a target is banned.

    A banned account, a deleted one and an ID that never registered all
    reach the same embed with the same text, so the three are
    indistinguishable from outside.
    """
    await accounts.register(other.id, {})
    await accounts.ban(other.id, banned_by=1, reason="cheating")

    await invoke(ProfileCommands.profile, cog, interaction, user=other)
    banned = interaction.embed.description
    interaction.sent.clear()

    unknown_user = FakeUser(700_999, name="Other")
    await invoke(ProfileCommands.profile, cog, interaction, user=unknown_user)

    assert banned == interaction.embed.description
    assert "ban" not in banned.lower()


# ── Rendering ─────────────────────────────────────────────────────────────────

async def test_a_profile_shows_only_the_configured_currencies(
    session:     AsyncSession,
    registered:  int,
    user:        FakeUser,
) -> None:
    config = build_config(currencies=["gold"])
    bot    = FakeBot(session, config)
    cog    = ProfileCommands(bot, config)

    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True

    balances = BalanceRepository(session)
    await balances.add_balance(registered, Currency.COIN, 250)
    await balances.add_balance(registered, Currency.GOLD, 7)

    await invoke(ProfileCommands.me, cog, interaction)

    fields = interaction.embed.fields
    balance_field = next(
        field for field in fields if "Balance" in field.name
    )
    assert "Gold" in balance_field.value
    assert "Coin" not in balance_field.value


async def test_a_profile_reports_completion_against_the_live_catalog(
    session:    AsyncSession,
    registered: int,
    user:       FakeUser,
    config,
    make_copy:  Callable[..., Awaitable[CardCopy]],
) -> None:
    """
    The catalog total is read per render, not captured at load.

    Admin tooling publishes a new catalog at runtime, so a cog that
    stored the count would keep reporting completion against the
    catalog as it was when the extension loaded.
    """
    bot = FakeBot(session, config, cards=4)
    cog = ProfileCommands(bot, config)

    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True

    await make_copy(registered, index=0)

    await invoke(ProfileCommands.me, cog, interaction)

    description = interaction.embed.description

    assert "**Cards:** `1`" in description
    assert "25.0%" in description


async def test_a_profile_drops_the_completion_share_for_an_empty_catalog(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
    make_copy:   Callable[..., Awaitable[CardCopy]],
) -> None:
    """
    An unbuilt catalog reports no cards, and no share is honest then.

    Dividing by it would raise, and rendering 0% would be a claim about
    the player rather than about the catalog.
    """
    await make_copy(registered, index=0)

    await invoke(ProfileCommands.me, cog, interaction)

    assert "%" not in interaction.embed.description


# ── Visitors ──────────────────────────────────────────────────────────────────

async def test_me_footers_the_profile_with_todays_visitors(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    registered:  int,
    other:       FakeUser,
) -> None:
    await accounts.register(other.id, {})
    viewer = FakeInteraction(interaction.client, other)
    await invoke(ProfileCommands.profile, cog, viewer, user=interaction.user)

    await invoke(ProfileCommands.me, cog, interaction)

    assert interaction.embed.footer.text == "1 visitor today"


async def test_a_profile_hides_the_visitor_count_from_everyone_but_its_owner(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    registered:  int,
    other:       FakeUser,
) -> None:
    """
    How many people looked is the owner's to know.

    The viewer is counted on the row either way, so the guard is what
    stops a visitor reading a figure that includes themselves.
    """
    await accounts.register(other.id, {})

    await invoke(ProfileCommands.profile, cog, interaction, user=other)

    assert interaction.embed.footer.text is None


# ── The Achievement Count ─────────────────────────────────────────────────────

async def test_a_profile_omits_the_count_with_no_achievements_configured(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    # A line reading "0 of 0" is a claim about the player rather than
    # about the file.
    await invoke(ProfileCommands.me, cog, interaction)

    assert "**Achievements:**" not in interaction.sent[-1]["embed"].description
