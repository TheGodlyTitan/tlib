from __future__ import annotations
from typing import TYPE_CHECKING

from bot.cogs.profile.commands import ProfileCommands
from bot.ui import (
    ProfileSection,
    ProfileView,
    ProfileEntry,
)

from .conftest import (
    FakeInteraction,
    build_config,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from lib.types import PlayerID


# The hub is what the next four features plug into, so these pin the
# seam rather than the wishlist's use of it: a section is anything
# with the method, it decides for itself whether it applies, and it
# cannot take the profile down with it.


# ── Section Doubles ───────────────────────────────────────────────────────────

class FakeSection:
    """
    A section that always contributes one option.

    Records the arguments the hub passed, which is the contract the
    four queued features will be written against.
    """

    def __init__(self, label: str = "Section") -> None:
        self.label = label
        self.calls: list[tuple[PlayerID, bool]] = []

    def profile_entry(self, target_id, *, is_self) -> ProfileEntry | None:
        self.calls.append((target_id, is_self))
        return _entry(self.label)


class SelfOnlySection:
    """
    A section that appears only on its owner's profile.

    This is the settings case the owner named: not every component is
    available to everyone, and the feature rather than the hub is what
    decides.
    """

    def profile_entry(self, target_id, *, is_self) -> ProfileEntry | None:
        if not is_self:
            return None
        return _entry("Settings")


class ExplodingSection:
    """Raises instead of answering, named for what it does."""

    def profile_entry(self, target_id, *, is_self) -> ProfileEntry | None:
        raise RuntimeError("section is broken")


class NotASection:
    """A loaded cog with nothing to put on a profile."""


# ── Reading The Hub ───────────────────────────────────────────────────────────

def _entry(label: str) -> ProfileEntry:
    """One section's option, named for the section."""
    return ProfileEntry(
        label    = label,
        summary  = f"Opens {label}",
        icon     = "star",
        on_click = _noop,
    )


async def _noop(interaction) -> None:
    pass


def options(view: ProfileView) -> list[str]:
    """
    The labels the profile's one select offers, in order.

    The hub draws a single select rather than a component per section,
    so what a section contributed is read off its options.
    """
    select, = view.children
    return [option.label for option in select.options]


# ── Protocol ──────────────────────────────────────────────────────────────────

def test_a_section_is_anything_with_the_method() -> None:
    """
    `ProfileSection` is structural, so a feature never imports it.

    That is what keeps the dependency one-way: the profile knows the
    shape and the four queued features know nothing about the profile.
    """
    assert isinstance(FakeSection(), ProfileSection)
    assert not isinstance(NotASection(), ProfileSection)


# ── Assembly ──────────────────────────────────────────────────────────────────

def test_a_configured_section_contributes_its_control(
    bot: FakeBot,
) -> None:
    bot.cogs["wishlist"] = FakeSection("Wishlist")

    view = ProfileView(
        bot, target_id=700_001, is_self=True, sections=["wishlist"],
    )

    assert options(view) == ["Wishlist"]


def test_sections_render_in_the_configured_order(
    bot: FakeBot,
) -> None:
    """
    The config list fixes the option order.

    Scanning the cog registry would leave it to whatever order the
    loader happened to use, which is why the order lives in
    `profile.yml` beside `currencies`.
    """
    bot.cogs["wishlist"] = FakeSection("Wishlist")
    bot.cogs["binder"]   = FakeSection("Binder")

    view = ProfileView(
        bot,
        target_id = 700_001,
        is_self   = True,
        sections  = ["binder", "wishlist"],
    )

    assert options(view) == ["Binder", "Wishlist"]


def test_a_section_is_told_whose_profile_it_is_on(
    bot: FakeBot,
) -> None:
    section = FakeSection()
    bot.cogs["wishlist"] = section

    ProfileView(
        bot, target_id=700_002, is_self=False, sections=["wishlist"],
    )

    assert section.calls == [(700_002, False)]


# ── Absence ───────────────────────────────────────────────────────────────────

def test_a_section_with_nothing_loaded_is_skipped(
    bot: FakeBot,
) -> None:
    """
    A feature can be listed before it is built.

    The queued features sit in `profile.yml` with no cog behind them
    for a while, and that has to render a profile rather than an
    error. `achievements` was the example until it was built, so this
    names one that is still only a word in the file.
    """
    view = ProfileView(
        bot, target_id=700_001, is_self=True, sections=["statistics"],
    )

    assert view.is_empty is True


def test_a_loaded_cog_without_the_method_is_skipped(
    bot: FakeBot,
) -> None:
    bot.cogs["draw"] = NotASection()

    view = ProfileView(
        bot, target_id=700_001, is_self=True, sections=["draw"],
    )

    assert view.is_empty is True


def test_a_section_that_does_not_apply_contributes_nothing(
    bot: FakeBot,
) -> None:
    bot.cogs["settings"] = SelfOnlySection()

    view = ProfileView(
        bot, target_id=700_002, is_self=False, sections=["settings"],
    )

    assert view.is_empty is True


def test_the_same_section_applies_on_its_owners_profile(
    bot: FakeBot,
) -> None:
    bot.cogs["settings"] = SelfOnlySection()

    view = ProfileView(
        bot, target_id=700_001, is_self=True, sections=["settings"],
    )

    assert options(view) == ["Settings"]


# ── Isolation ─────────────────────────────────────────────────────────────────

def test_a_failing_section_does_not_take_the_profile_with_it(
    bot: FakeBot,
) -> None:
    """
    The hub calls into packages the profile does not own.

    An uncaught exception from any `profile_entry` would surface as a
    failed `/me` rather than as one missing option, which is
    `ExtensionLoader`'s rule applied one level down.
    """
    bot.cogs["binder"]   = ExplodingSection()
    bot.cogs["wishlist"] = FakeSection("Wishlist")

    view = ProfileView(
        bot,
        target_id = 700_001,
        is_self   = True,
        sections  = ["binder", "wishlist"],
    )

    assert options(view) == ["Wishlist"]


# ── The Command's Side ────────────────────────────────────────────────────────

async def test_a_profile_with_no_sections_is_sent_as_a_bare_embed(
    cog:         ProfileCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    """
    `sections: []` renders exactly what the profile rendered before.

    That is what makes the field safe to ship ahead of the features
    that fill it.
    """
    await ProfileCommands.me.callback(cog, interaction)

    assert "view" not in interaction.sent[0]


async def test_a_profile_with_a_section_is_sent_with_its_view(
    session,
    user:       FakeUser,
    registered: int,
) -> None:
    config = build_config(sections=["wishlist"])
    bot    = FakeBot(session, config)
    bot.cogs["wishlist"] = FakeSection("Wishlist")

    cog         = ProfileCommands(bot, config)
    interaction = FakeInteraction(bot, user)
    interaction.response.deferred = True

    await ProfileCommands.me.callback(cog, interaction)

    view = interaction.sent[0]["view"]
    assert options(view) == ["Wishlist"]


# ── The Return Leg ────────────────────────────────────────────────────────────

async def test_open_profile_edits_the_message_it_was_called_from(
    session,
    user:       FakeUser,
    registered: int,
) -> None:
    """
    Every caller is a Back button, so its page has to be replaced.

    A reply would leave the page the player is walking out of on screen,
    carrying controls that still work.
    """
    config = build_config(sections=["wishlist"])
    bot    = FakeBot(session, config)
    bot.cogs["wishlist"] = FakeSection("Wishlist")

    cog      = ProfileCommands(bot, config)
    clicking = FakeInteraction(bot, user)

    await cog.open_profile(clicking, user, is_self=True)

    edited = clicking.response.edited

    assert clicking.sent == []
    assert "Your Profile" in edited["embed"].description
    assert options(edited["view"]) == ["Wishlist"]


async def test_open_profile_clears_the_components_of_a_bare_profile(
    cog:        ProfileCommands,
    bot:        FakeBot,
    user:       FakeUser,
    registered: int,
) -> None:
    """
    `sections: []` leaves nothing to navigate to, and an edit that
    passed no view would keep the components of the page it replaced.
    """
    clicking = FakeInteraction(bot, user)

    await cog.open_profile(clicking, user, is_self=True)

    assert clicking.response.edited["view"] is None
