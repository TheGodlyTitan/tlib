from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import (
    WishlistUnavailableEmbed,
    WishlistEmbed,
)
from bot.cogs.wishlist.commands import (
    WishlistCommands,
    COG_NAME,
)

from .conftest import FakeInteraction, FakeUser

from database.repositories import SettingRepository
from lib.enums import Setting

if TYPE_CHECKING:
    from database.types import AsyncSession
    from database.repositories import WishlistRepository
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


# ── Identity ──────────────────────────────────────────────────────────────────

def test_the_cog_registers_under_the_name_the_other_extensions_use() -> None:
    """
    The catalog and the profile reach this cog by name, not by import.

    Both call `bot.get_cog("wishlist")` and render nothing when it
    answers with None, so a rename here would make their controls
    vanish silently in production. This is the assertion that turns
    that into a failing test instead.
    """
    assert COG_NAME == "wishlist"
    assert WishlistCommands.__cog_name__ == "wishlist"


# ── /wishlist ─────────────────────────────────────────────────────────────────

async def test_wishlist_renders_the_invokers_own_list(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(WishlistCommands.wishlist, cog, interaction)

    embed = interaction.embed
    assert isinstance(embed, WishlistEmbed)
    assert f"<@{registered}>" in embed.description


async def test_wishlist_renders_the_self_heading(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(WishlistCommands.wishlist, cog, interaction)

    assert "Your Wishlist" in interaction.embed.description


async def test_wishlist_names_another_player_in_the_heading(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    other:       FakeUser,
    registered:  int,
) -> None:
    await accounts.register(other.id, {})

    await invoke(WishlistCommands.wishlist, cog, interaction, user=other)

    assert "Other" in interaction.embed.description
    assert "Your Wishlist" not in interaction.embed.description


async def test_wishlist_lists_the_prints_a_player_wants(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    wishes:      WishlistRepository,
    catalog:     dict,
    registered:  int,
) -> None:
    holo = catalog["charizard_prints"][1]
    await wishes.set_card_wishes(registered, [], [holo.id])

    await invoke(WishlistCommands.wishlist, cog, interaction)

    assert "Charizard #4 [Holofoil]" in interaction.embed.description


async def test_wishlist_shows_several_prints_of_one_card_as_several_rows(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    wishes:      WishlistRepository,
    catalog:     dict,
    registered:  int,
) -> None:
    prints = catalog["charizard_prints"]
    await wishes.set_card_wishes(registered, [], [p.id for p in prints])

    await invoke(WishlistCommands.wishlist, cog, interaction)

    description = interaction.embed.description
    assert "Charizard #4 [Holofoil]" in description
    assert "Charizard #4 [1st Edition]" in description


async def test_wishlist_counts_against_the_configured_capacity(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    wishes:      WishlistRepository,
    catalog:     dict,
    registered:  int,
) -> None:
    holo = catalog["charizard_prints"][1]
    await wishes.set_card_wishes(registered, [], [holo.id])

    await invoke(WishlistCommands.wishlist, cog, interaction)

    assert "**Wishes:** `1` / `25`" in interaction.embed.description


# ── Unavailable ───────────────────────────────────────────────────────────────

async def test_wishlist_is_unavailable_for_a_target_with_no_account(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    other:       FakeUser,
    registered:  int,
) -> None:
    await invoke(WishlistCommands.wishlist, cog, interaction, user=other)

    assert isinstance(interaction.embed, WishlistUnavailableEmbed)


async def test_an_unavailable_target_is_not_told_apart_from_a_banned_one(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    other:       FakeUser,
    registered:  int,
) -> None:
    """
    A ban is never visible through somebody else's wishlist.

    The unregistered and the banned case render the same embed, so a
    player cannot use `/wishlist` as a ban probe.
    """
    await accounts.register(other.id, {})
    await accounts.ban(other.id, reason="testing", banned_by=registered)

    await invoke(WishlistCommands.wishlist, cog, interaction, user=other)

    assert isinstance(interaction.embed, WishlistUnavailableEmbed)
    assert "ban" not in interaction.embed.description.lower()


# ── Privacy ───────────────────────────────────────────────────────────────────

async def test_a_closed_wishlist_reads_as_unavailable_to_another_player(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    session:     AsyncSession,
    accounts:    AccountService,
    other:       FakeUser,
    registered:  int,
) -> None:
    """
    The same answer a target with no account gets.

    `PUBLIC_WISHLIST` off is the owner's business and not the reader's,
    so it reads like every other reason there is nothing to show.
    """
    await accounts.register(other.id, {})
    await SettingRepository(session).set_setting(
        other.id, Setting.PUBLIC_WISHLIST, False,
    )

    await invoke(WishlistCommands.wishlist, cog, interaction, user=other)

    assert isinstance(interaction.embed, WishlistUnavailableEmbed)


async def test_a_closed_wishlist_still_opens_for_its_owner(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    session:     AsyncSession,
    registered:  int,
) -> None:
    # The setting is about other players, and the owner is never one.
    await SettingRepository(session).set_setting(
        registered, Setting.PUBLIC_WISHLIST, False,
    )

    await invoke(WishlistCommands.wishlist, cog, interaction)

    assert isinstance(interaction.embed, WishlistEmbed)


# ── Empty ─────────────────────────────────────────────────────────────────────

async def test_an_empty_own_list_points_at_the_catalog(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await invoke(WishlistCommands.wishlist, cog, interaction)

    assert "/catalog card" in interaction.embed.description


async def test_an_empty_other_list_does_not_point_at_the_catalog(
    cog:         WishlistCommands,
    interaction: FakeInteraction,
    accounts:    AccountService,
    other:       FakeUser,
    registered:  int,
) -> None:
    await accounts.register(other.id, {})

    await invoke(WishlistCommands.wishlist, cog, interaction, user=other)

    description = interaction.embed.description
    assert "/catalog card" not in description
    assert "isn't looking for anything" in description
