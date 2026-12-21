from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace

import pytest
from discord.utils import MISSING
from discord import (
    Color,
    Embed,
)

from tests.fakes import FakeAPI

from bot.cogs.draw.broadcast import DrawBroadcast
from bot.embeds import (
    AchievementsEarnedEmbed,
    BroadcastedDrawEmbed,
    DiscardedDrawEmbed,
    DisplayedDrawEmbed,
    HiddenDrawEmbed,
)
from api.achievements import AchievementDefinition
from api.draw import DiscardOutcome
from bot.ui.views.draw import DrawView

from .conftest import (
    build_leveling_config,
    config_kwargs,
    build_cog_config,
    build_config,
)

if TYPE_CHECKING:
    from api.draw import DrawService


# The display layer is where the previous version's cache-API breakage lived:
# `card.types`, `card.expansion_name` and `print_.variant.label` are all gone
# from cache v2, and each raised `AttributeError` at render time. Rendering a
# real result is what catches that, so these build embeds from an actual draw.


# Every result embed takes the tier palette, and these tests are about what
# the embeds say rather than what colour they say it in — so they all read
# one palette, built from the same config the suite builds everywhere else.
COLORS = build_cog_config().colors


# ── Doubles ───────────────────────────────────────────────────────────────────

class FakeIcons:
    """Stands in for `IconRegistry` — every lookup is a recognisable token."""

    def get(self, key: str) -> str:
        return f":{key}:"

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_currency(self, currency) -> str:
        return f":{currency.value}:"

    def get_rarity(self, rarity) -> str:
        return f":{rarity.value}:"

    def get_expansion(self, expansion_id: str) -> str:
        return f":{expansion_id}:"

    def get_pokeball(self, ball) -> str:
        return f":{ball.value}:"

    def get_card(self, supertype, energy, subtypes) -> str:
        return ":card:"


class FakeUser:
    def __init__(self, id: int = 500_001) -> None:
        self.id      = id
        self.name    = "Tester"
        self.mention = f"<@{id}>"


class FakeChannel:
    def __init__(self) -> None:
        self.sent: list = []

    async def send(self, **kwargs) -> None:
        self.sent.append(kwargs)


class ExplodingChannel:
    async def send(self, **kwargs) -> None:
        raise RuntimeError("channel is on fire")


class FakeBot:
    def __init__(self, channel=None, cog=None) -> None:
        self.icons    = FakeIcons()
        self._channel = channel
        self._cog     = cog

    def get_channel(self, channel_id: int):
        return self._channel

    def get_cog(self, name: str):
        return self._cog

    async def is_owner(self, user) -> bool:
        return False


class FakeResponse:
    def __init__(self) -> None:
        self.edits:    list[dict] = []
        self.sent:     list[dict] = []
        self.deferred: bool       = False

    async def edit_message(self, **kwargs) -> None:
        self.edits.append(kwargs)

    async def send_message(self, *args, **kwargs) -> None:
        self.sent.append(kwargs)

    async def defer(self, *args, **kwargs) -> None:
        self.deferred = True


class FakeMessage:
    def __init__(self) -> None:
        self.edits: list[dict] = []

    async def edit(self, **kwargs) -> None:
        self.edits.append(kwargs)


class FakeInteraction:
    """Stands in for a component interaction."""

    def __init__(self, bot: FakeBot, user: FakeUser) -> None:
        self.user     = user
        self.client   = bot
        self.response = FakeResponse()
        self.message  = FakeMessage()


class RecordingHandlers:
    """The cog's side of the controls, recorded instead of run."""

    def __init__(self) -> None:
        self.discarded: list = []

    async def on_discard(self, interaction, result) -> Embed:
        self.discarded.append(result)
        return Embed(description="discarded")


@pytest.fixture
def icons() -> FakeIcons:
    return FakeIcons()


@pytest.fixture
async def drawn(service: DrawService, player):
    """A real committed draw, for the display layer to render."""
    return await service.draw(player.id)


# ── Displayed Embed ───────────────────────────────────────────────────────────

async def test_the_displayed_embed_renders(icons, drawn) -> None:
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    assert embed.description
    assert drawn.card.name in embed.description


async def test_the_displayed_embed_names_the_expansion(icons, drawn) -> None:
    # `card.expansion.name` through the graph — the previous version read
    # `card.expansion_name`, which cache v2 does not have.
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    assert drawn.card.expansion.name in embed.description


async def test_the_displayed_embed_names_the_rarity(icons, drawn) -> None:
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    assert drawn.card.rarity.label in embed.description


async def test_the_displayed_embed_shows_the_variant_label(
    icons,
    service: DrawService,
    player,
) -> None:
    # `print_.variant` is a plain string in cache v2; the previous version
    # read `.label` off it.
    result = await service.draw_specific(player.id, "holo-4a")

    embed = DisplayedDrawEmbed(icons, result, COLORS)

    assert "Holofoil" in embed.description


async def test_the_displayed_embed_omits_a_variant_for_a_primary_print(
    icons,
    service: DrawService,
    player,
) -> None:
    result = await service.draw_specific(player.id, "core-1")

    embed = DisplayedDrawEmbed(icons, result, COLORS)

    assert "(None)" not in embed.description


async def test_the_displayed_embed_footers_the_copy_identity(icons, drawn) -> None:
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    assert drawn.copy.tag in embed.footer.text
    assert drawn.card.id in embed.footer.text


async def test_the_displayed_embed_is_coloured_for_its_tier(icons, drawn) -> None:
    # The whole point of the palette: how special a pull was is legible
    # before a word of the embed is read.
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    assert embed.color == COLORS.of(drawn.tier)


async def test_the_displayed_embed_sets_the_artwork(
    icons,
    session,
    store,
    pools,
    player,
) -> None:
    # `artwork_url` falls back to the card's art for a variant with none of
    # its own, so the embed needs no fallback of its own.
    from api.draw import DrawService
    from random import Random

    config = build_config(pity={"enabled": False})
    leveling = build_leveling_config()

    service = DrawService(
        session, catalog=store, pools=pools,
        unlocks=leveling.unlocks, rng=Random(3),
        **config_kwargs(config),
    )
    result = await service.draw_specific(player.id, "core-1")

    embed = DisplayedDrawEmbed(icons, result, COLORS)

    # The test catalog has no image urls, so nothing is set — the assertion
    # is that building it does not raise on the None.
    assert embed.image.url is None


async def test_the_displayed_embed_shows_earnings(icons, drawn) -> None:
    embed = DisplayedDrawEmbed(icons, drawn, COLORS)

    for currency in drawn.earnings:
        assert currency.label in embed.description


# ── Hidden Embed ──────────────────────────────────────────────────────────────

async def test_the_hidden_embed_spoilers_the_card(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    assert f"||**`{drawn.card.name}`**||" in embed.description


async def test_the_hidden_embed_hides_identifying_icons(icons, drawn) -> None:
    # The previous version spoilered the text but rendered the energy,
    # rarity and expansion icons in the clear on the same lines — which
    # between them give the pull away and make the reveal pointless.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    assert f":{drawn.card.rarity.value}:" not in embed.description
    assert f":{drawn.card.expansion_id}:" not in embed.description
    assert ":card:" not in embed.description


async def test_the_hidden_embed_uses_a_neutral_mask_icon(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    assert f":{HiddenDrawEmbed.MASK_ICON}:" in embed.description


async def test_the_hidden_embed_points_at_the_attachment(icons, drawn) -> None:
    # Bare filename, not the relative path — Discord resolves
    # `attachment://` against the names of files sent with the message.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    assert embed.image.url == "attachment://card_backside.png"


async def test_the_hidden_embed_drops_the_placeholder_without_images(
    icons,
    drawn,
) -> None:
    # A player who switched the images off is not shown a card back
    # either — the setting is about images, not about which one.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal, images=False)

    assert embed.image.url is None


async def test_the_hidden_embed_keeps_currency_icons_visible(icons, drawn) -> None:
    # What a draw paid does not identify the card, and masking these too
    # would leave a column of question marks with no information at all.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    for currency in drawn.earnings:
        assert f":{currency.value}:" in embed.description


async def test_the_hidden_embed_stays_neutral(icons, drawn) -> None:
    # A tier colour on a face-down result announces the pull before the
    # player has pressed anything, so the hidden embed takes none.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    embed = HiddenDrawEmbed(icons, drawn, display.reveal)

    assert embed.color == Color.dark_grey()


# ── View ──────────────────────────────────────────────────────────────────────

def build_view(
    icons,
    drawn,
    reveal,
    handlers: RecordingHandlers | None = None,
    **settings,
) -> DrawView:
    """
    Build a `DrawView` whose Discard handoff is recorded.

    Every player setting defaults to on, so a case that does not name
    one gets the behaviour this client's own config asks for.
    """
    handlers = handlers if handlers is not None else RecordingHandlers()
    return DrawView(
        icons      = icons,
        result     = drawn,
        reveal     = reveal,
        colors     = COLORS,
        player_id  = drawn.copy.player_id,
        on_discard = handlers.on_discard,
        **settings,
    )


def build_interaction(player_id: int) -> FakeInteraction:
    """An interaction from the drawing player."""
    return FakeInteraction(FakeBot(), FakeUser(player_id))


async def test_a_common_pull_starts_revealed(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 1_000_000})

    view = build_view(icons, drawn, display.reveal)

    assert view.is_hidden is False
    assert [item.label for item in view.children] == ["Discard"]


async def test_a_rare_pull_starts_hidden(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal)

    assert view.is_hidden is True
    assert len(view.children) == 1


async def test_a_disabled_reveal_never_hides(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": False, "threshold": 2})

    view = build_view(icons, drawn, display.reveal)

    assert view.is_hidden is False


async def test_a_hidden_view_renders_the_hidden_embed(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal)

    assert isinstance(view.get_embed(), HiddenDrawEmbed)


async def test_a_revealed_view_renders_the_displayed_embed(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 1_000_000})

    view = build_view(icons, drawn, display.reveal)

    assert isinstance(view.get_embed(), DisplayedDrawEmbed)


async def test_a_hidden_view_attaches_the_placeholder(icons, drawn) -> None:
    # The previous version called `.name` on a `str` here, so every hidden
    # draw with a local placeholder raised before it could send.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal)
    file = view.get_file()

    assert file is not MISSING
    assert file.filename == "card_backside.png"


async def test_a_hidden_view_without_images_shows_no_placeholder(
    icons,
    drawn,
) -> None:
    # Both halves of it: no card back on the embed, and no upload to go
    # with the message — an `attachment://` url with nothing attached
    # renders as a broken image rather than as no image.
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal, images=False)

    assert view.is_hidden is True
    assert view.get_embed().image.url is None
    assert view.get_file() is MISSING
    assert view.get_attachments() == []


async def test_a_revealed_view_attaches_nothing(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 1_000_000})

    view = build_view(icons, drawn, display.reveal)

    assert view.get_file() is MISSING


async def test_a_remote_placeholder_attaches_nothing(icons, drawn) -> None:
    display = build_cog_config(reveal={
        "enabled": True, "threshold": 2,
        "image_url": "https://example.test/back.png",
    })

    view = build_view(icons, drawn, display.reveal)

    assert view.get_file() is MISSING


# ── Controls ──────────────────────────────────────────────────────────────────

async def test_a_hidden_view_offers_only_the_reveal(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal)

    assert [item.label for item in view.children] == ["Reveal"]


async def test_revealing_opens_the_discard(icons, drawn) -> None:
    display     = build_cog_config(reveal={"enabled": True, "threshold": 2})
    view        = build_view(icons, drawn, display.reveal)
    interaction = build_interaction(drawn.copy.player_id)

    await view.reveal_result(interaction)

    assert view.is_hidden is False
    assert [item.label for item in view.children] == ["Discard"]


async def test_pressing_discard_hands_the_result_over(icons, drawn) -> None:
    display     = build_cog_config()
    handlers    = RecordingHandlers()
    view        = build_view(
        icons, drawn, display.reveal, handlers, confirm=False,
    )
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)

    assert handlers.discarded == [drawn]
    assert len(interaction.response.edits) == 1
    assert interaction.response.edits[0]["embed"].description == "discarded"


async def test_discarding_takes_the_controls_off(icons, drawn) -> None:
    """
    The payout is the end of the message.

    The copy is gone, so a button still offering to throw it away would
    answer nothing — it comes off with the edit that pays for it.
    """
    display     = build_cog_config()
    view        = build_view(icons, drawn, display.reveal, confirm=False)
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)

    assert view.children == []
    assert view.is_finished() is True
    assert interaction.response.edits[0]["view"] is None


async def test_a_second_discard_press_is_dropped(icons, drawn) -> None:
    """
    One message discards one copy.

    The copy is already gone by the second press, and the service
    refuses it — but the payout is the thing worth never asking for
    twice, so the view stops it before the handoff.
    """
    display     = build_cog_config()
    handlers    = RecordingHandlers()
    view        = build_view(
        icons, drawn, display.reveal, handlers, confirm=False,
    )
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)
    await view.discard_result(interaction)

    assert len(handlers.discarded) == 1


async def test_the_confirm_pair_puts_cancel_first(icons, drawn) -> None:
    """
    The way out sits under the cursor.

    Cancel takes the place Discard was pressed in, so a second press
    on the same spot keeps the card rather than throwing it away.
    """
    display     = build_cog_config()
    handlers    = RecordingHandlers()
    view        = build_view(icons, drawn, display.reveal, handlers)
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)

    assert [item.label for item in view.children] == ["Cancel", "Confirm"]
    assert handlers.discarded == []


async def test_confirming_hands_the_result_over(icons, drawn) -> None:
    display     = build_cog_config()
    handlers    = RecordingHandlers()
    view        = build_view(icons, drawn, display.reveal, handlers)
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)
    await view.discard_result(interaction)

    assert handlers.discarded == [drawn]


async def test_cancelling_the_discard_puts_discard_back(icons, drawn) -> None:
    display     = build_cog_config()
    handlers    = RecordingHandlers()
    view        = build_view(icons, drawn, display.reveal, handlers)
    interaction = build_interaction(drawn.copy.player_id)

    await view.discard_result(interaction)
    await view.cancel_discard(interaction)

    assert [item.label for item in view.children] == ["Discard"]
    assert handlers.discarded == []


# ── Timeout ───────────────────────────────────────────────────────────────────

async def test_the_timeout_takes_the_controls_off_the_message(
    icons,
    drawn,
) -> None:
    """
    An unanswered result keeps its card and loses its buttons.

    The embed is left out of the edit on purpose: the card is already
    on screen, and rendering it again would change nothing.
    """
    display = build_cog_config()
    view    = build_view(icons, drawn, display.reveal)
    message = FakeMessage()

    view.attach(message)
    await view.on_timeout()

    assert view.children == []
    assert message.edits[-1]["view"] is None
    assert message.edits[-1]["embed"] is MISSING


async def test_the_timeout_reveals_a_hidden_result(icons, drawn) -> None:
    """
    The card is turned over before the Reveal button goes away.

    Otherwise a player who stepped away is left with a face-down card
    and nothing left on the message to turn it over with.
    """
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})
    view    = build_view(icons, drawn, display.reveal)
    message = FakeMessage()

    view.attach(message)
    await view.on_timeout()

    assert view.is_hidden is False
    assert isinstance(message.edits[-1]["embed"], DisplayedDrawEmbed)
    assert message.edits[-1]["attachments"] == []


# ── Discarded Embed ───────────────────────────────────────────────────────────

async def test_the_discarded_embed_names_the_card_and_the_payout(
    icons,
    drawn,
) -> None:
    outcome = DiscardOutcome(coins=5, balance=12)

    embed = DiscardedDrawEmbed(icons, drawn.card, outcome)

    assert drawn.card.name in embed.description
    assert "(+5)" in embed.description
    assert "`12`" in embed.description


# ── Achievement Embed ─────────────────────────────────────────────────────────

# A draw is the only thing that raises an achievement event today, so
# the embed announcing one is read here rather than in a suite of its
# own. What it is handed is definitions, which is what the service
# returns.

def build_definition(name: str, **overrides) -> AchievementDefinition:
    """One definition, as the service would hand it over."""
    return AchievementDefinition.model_validate({
        "id":          name,
        "name":        name.replace("_", " ").title(),
        "description": f"Do the {name} thing",
        "group":       "draw",
        "difficulty":  "easy",
        "trigger": {
            "method":     "count_stat",
            "stat":       "draws_total",
            "comparison": "gte",
            "target":     100,
        },
    } | overrides)


async def test_the_achievement_embed_names_what_was_earned(icons) -> None:
    embed = AchievementsEarnedEmbed(icons, [build_definition("draw_rookie")])

    assert "Achievement Earned" in embed.description
    assert "Draw Rookie" in embed.description
    assert "Do the draw_rookie thing" in embed.description


async def test_the_achievement_embed_counts_several(icons) -> None:
    embed = AchievementsEarnedEmbed(icons, [
        build_definition("draw_rookie"),
        build_definition("draw_novice"),
    ])

    assert "2 Achievements Earned" in embed.description
    assert "Draw Rookie" in embed.description
    assert "Draw Novice" in embed.description


async def test_the_achievement_embed_sums_the_reward(icons) -> None:
    embed = AchievementsEarnedEmbed(icons, [
        build_definition("draw_rookie", reward={
            "xp": 50, "currency": {"coin": 250},
        }),
        build_definition("draw_novice", reward={
            "xp": 100, "currency": {"coin": 500, "gold": 2},
        }),
    ])

    field = embed.fields[0]

    assert "150` XP" in field.value
    assert "750`"    in field.value
    assert "2`"      in field.value


async def test_the_achievement_embed_drops_the_reward_field_when_unpaid(
    icons,
) -> None:
    # A definition with no reward block is its own reward, and a field
    # reading "no reward" would make earning one a disappointment.
    embed = AchievementsEarnedEmbed(icons, [build_definition("draw_rookie")])

    assert embed.fields == []


async def test_the_achievement_embed_names_a_hidden_achievement(
    icons,
) -> None:
    # `hidden` conceals an entry until it is earned, and this is the
    # moment it is earned.
    embed = AchievementsEarnedEmbed(icons, [
        build_definition("secret_draw", hidden=True),
    ])

    assert "Secret Draw" in embed.description


# ── Broadcast ─────────────────────────────────────────────────────────────────

def broadcast(enabled: bool = True, threshold: int = 1_000, channel=None):
    """A `DrawBroadcast` over a fake bot and channel."""
    display = build_cog_config(
        reveal={"enabled": False, "threshold": 2},
        broadcast={
            "enabled": enabled,
            "channel_id": 1234567890123456789,
            "threshold": threshold,
        },
    )
    return DrawBroadcast(FakeBot(channel), display.broadcast, display.colors)


async def test_a_rare_pull_is_eligible(drawn) -> None:
    # Rarer means *lower* odds. The previous version computed the inverse
    # into a variable it named `eligible`, returned False when it was true,
    # and logged `not eligible` — correct behaviour that read as a bug.
    assert broadcast(threshold=2).is_eligible(drawn) is True


async def test_a_common_pull_is_not_eligible(drawn) -> None:
    assert broadcast(threshold=1_000_000).is_eligible(drawn) is False


async def test_a_disabled_broadcast_is_never_eligible(drawn) -> None:
    assert broadcast(enabled=False, threshold=2).is_eligible(drawn) is False


async def test_a_granted_print_is_never_eligible(
    service: DrawService,
    make_service,
    make_pools,
    player,
) -> None:
    # Zero odds mean the pool does not hold it — announcing an admin grant as
    # a lucky pull would be a lie to the whole server.
    narrow = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})
    result = await narrow.draw_specific(player.id, "holo-4a")

    assert result.odds == 0.0
    assert broadcast(threshold=2).is_eligible(result) is False


async def test_a_broadcast_is_sent_to_the_channel(drawn) -> None:
    channel = FakeChannel()

    await broadcast(threshold=2, channel=channel).send(FakeUser(), drawn)

    assert len(channel.sent) == 1
    assert isinstance(channel.sent[0]["embed"], BroadcastedDrawEmbed)


async def test_a_missing_channel_does_not_raise(drawn) -> None:
    # The draw is already committed by the time a broadcast is attempted, so
    # an unreachable channel must not turn a successful pull into an error.
    await broadcast(threshold=2, channel=None).send(FakeUser(), drawn)


async def test_a_failing_channel_does_not_raise(drawn) -> None:
    await broadcast(threshold=2, channel=ExplodingChannel()).send(FakeUser(), drawn)


# ── Broadcast Embed ───────────────────────────────────────────────────────────

async def test_the_broadcast_embed_mentions_the_player(icons, drawn) -> None:
    user = FakeUser()

    embed = BroadcastedDrawEmbed(icons, user, drawn, COLORS)

    assert user.mention in embed.description


async def test_the_broadcast_embed_renders_a_variant(
    icons,
    service: DrawService,
    player,
) -> None:
    result = await service.draw_specific(player.id, "holo-4a")

    embed = BroadcastedDrawEmbed(icons, FakeUser(), result, COLORS)

    assert "Holofoil" in embed.description


async def test_the_broadcast_embed_states_the_odds(icons, drawn) -> None:
    embed = BroadcastedDrawEmbed(icons, FakeUser(), drawn, COLORS)

    assert "1 in " in embed.description


async def test_the_broadcast_embed_omits_unknown_odds(
    icons,
    make_service,
    make_pools,
    player,
) -> None:
    narrow = make_service(pools=make_pools({"core-1": 1.0}), pity={"enabled": False})
    result = await narrow.draw_specific(player.id, "holo-4a")

    embed = BroadcastedDrawEmbed(icons, FakeUser(), result, COLORS)

    assert "1 in ?" in embed.description


async def test_the_broadcast_embed_never_publishes_the_copy_tag(
    icons,
    drawn,
) -> None:
    # A tag is how its owner addresses a card in their own collection.
    embed = BroadcastedDrawEmbed(icons, FakeUser(), drawn, COLORS)

    assert drawn.copy.tag not in embed.footer.text


# ── The Player's Draw Settings ────────────────────────────────────────────────

# The three the draw command reads in one go. Each narrows what this
# client's own config already allows, so every case here turns one
# off against a config that would otherwise do the opposite.

async def test_reveals_off_opens_a_pull_this_client_would_cover(
    icons,
    drawn,
) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal, reveals=False)

    assert not view.is_hidden


async def test_reveals_on_still_covers_it(icons, drawn) -> None:
    display = build_cog_config(reveal={"enabled": True, "threshold": 2})

    view = build_view(icons, drawn, display.reveal, reveals=True)

    assert view.is_hidden


async def test_reveals_on_never_covers_a_pull_the_client_would_not(
    icons,
    drawn,
) -> None:
    # The player's setting narrows the client's gate; it cannot widen
    # it, so leaving reveals on does not hide an ordinary pull.
    display = build_cog_config(
        reveal = {"enabled": True, "threshold": 1_000_000},
    )

    view = build_view(icons, drawn, display.reveal, reveals=True)

    assert not view.is_hidden


def with_artwork(result, url: str = "https://example.invalid/art.png"):
    """
    The same result, over a print that carries artwork.

    The test catalog holds no image URLs, so an embed built from it
    sets no image whatever the setting says. Without this the cases
    below would pass against a `_set_image` that never read the
    setting at all.
    """
    illustrated = replace(result.print, image_url=url)
    return replace(result, roll=replace(result.roll, print=illustrated))


async def test_images_on_carries_the_artwork(icons, drawn) -> None:
    result = with_artwork(drawn)

    embed = DisplayedDrawEmbed(icons, result, COLORS, True)

    assert embed.image.url == "https://example.invalid/art.png"


async def test_images_off_leaves_the_embed_without_one(icons, drawn) -> None:
    result = with_artwork(drawn)

    embed = DisplayedDrawEmbed(icons, result, COLORS, False)

    assert embed.image.url is None


async def test_images_off_changes_nothing_else_on_the_embed(
    icons,
    drawn,
) -> None:
    result = with_artwork(drawn)

    shown  = DisplayedDrawEmbed(icons, result, COLORS, True)
    hidden = DisplayedDrawEmbed(icons, result, COLORS, False)

    assert hidden.description == shown.description
    assert hidden.color == shown.color
