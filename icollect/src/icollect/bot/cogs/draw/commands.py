from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.checks import (
    draw_cooldown,
    is_registered,
    defer,
)
from bot.handler import handle_command_error
from bot.embeds import (
    AchievementsEarnedEmbed,
    UnexpectedErrorEmbed,
    DiscardedDrawEmbed,
    LevelUpEmbed,
)
from bot.errors import DrawFeatureDisabled
from bot.utils import notify
from bot.ui import (
    ChallengeView,
    DrawView,
)

from api.achievements import AchievementEvent
from lib.enums import (
    NotifyTarget,
    Setting,
)
from api.draw import (
    DrawPoolUnavailable,
    ChallengeRegistry,
    BotDetector,
)

from .broadcast import DrawBroadcast

if TYPE_CHECKING:
    from lib.types import (
        PlayerID,
        CopyID,
    )
    from bot.client import BotClient
    from api.achievements import AchievementDefinition
    from api.settings import PlayerSettings
    from .config import DrawCogConfig
    from api.draw import (
        DiscardOutcome,
        CooldownConfig,
        DrawAPIConfig,
        DrawResult,
    )


LOG = logging.getLogger(__name__)


class DrawCommands(
    commands.Cog,
    name        = "draw",
    description = "Draw and collect a randomized pokemon card.",
):
    """
    Commands for drawing cards from the draw pool.

    Commands
    --------
    `/draw` - Draw a single random card.

    The order of the guards
    -----------------------
    A draw passes four gates, cheapest first, and the order is deliberate:

    1. `interaction_check` — is the feature on at all.
    2. `dynamic_cooldown` — is this player allowed to draw yet.
    3. `is_registered` — do they have an account. From `accounts`, so the
       refusal is that extension's embed rather than one restated here.
    4. Pool availability, then anti-automation, in the body.

    Pool availability sits in the body rather than in a check because it is
    the one gate that can change between the check and the draw — a pool
    rebuild is a runtime event — and because raising it from a check would
    report it as a `CheckFailure` rather than as a state of the world.
    """

    def __init__(
        self,
        bot:   BotClient,
        rules: DrawAPIConfig,
    ) -> None:
        self._bot   = bot
        self._rules = rules

        display = bot.app_config.discord.draw

        self._broadcast = DrawBroadcast(bot, display.broadcast, display.colors)
        self._detector  = BotDetector(
            rules.antibot,
            cooldown = rules.cooldown.per_seconds,
        )
        self._challenges = ChallengeRegistry(display.challenge)

        self._warn_on_empty_pools()

    # ── Live State ────────────────────────────────────────────────────────────
    #
    # Read through to the bot rather than captured in `__init__`: admin
    # tooling rebuilds the pools at runtime, and a stored reference would
    # keep drawing from the pools as they were at load time.

    @property
    def _pools(self):
        """The live pool manager."""
        return self._bot.pools

    @property
    def _display(self) -> DrawCogConfig:
        """How this client shows a draw, and whether it offers one."""
        return self._bot.app_config.discord.draw

    # ── Startup Checks ────────────────────────────────────────────────────────

    def _warn_on_empty_pools(self) -> None:
        """
        Log every configured pool that has nothing drawable.

        At load rather than on first use: an empty pool is a configuration
        or content problem, and the moment to find out is startup, not the
        moment a player is refused a draw. Not fatal — a pity pool can be
        empty while the standard pool works, and refusing to load the
        extension would take `/draw` down for a fault that only affects
        part of it.
        """
        for pool_id in self._rules.pool_ids:
            if pool_id not in self._pools:
                LOG.error(
                    "Draw pool %r is configured but does not exist — /draw "
                    "will refuse any draw that resolves to it.",
                    pool_id,
                )
                continue

            if self._pools.get_pool(pool_id).is_empty:
                LOG.error(
                    "Draw pool %r holds nothing drawable — /draw will refuse "
                    "any draw that resolves to it.",
                    pool_id,
                )

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def cooldown_config(self) -> CooldownConfig:
        """
        The live cooldown settings.

        Public because `draw_cooldown` reads it: a module-level factory has
        no instance to reach through, so it resolves the cog by name and
        asks, rather than reaching into the cog's privates from outside
        the class.
        """
        return self._rules.cooldown

    @property
    def has_drawable_pool(self) -> bool:
        """Whether the standard pool currently holds anything rollable."""
        pool_id = self._rules.pool_id
        if pool_id not in self._pools:
            return False
        return not self._pools.get_pool(pool_id).is_empty

    # ── Interaction Check ─────────────────────────────────────────────────────

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """
        Refuse every command in this cog while draws are switched off.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The invocation to check.

        Returns
        -------
        `bool`
            True when the feature is enabled.

        Raises
        ------
        `DrawFeatureDisabled`
            When it is not.
        """
        if not self._display.enabled:
            LOG.debug(
                "Draw blocked — feature disabled (%s, %s)",
                interaction.user.name,
                interaction.user.id,
            )
            raise DrawFeatureDisabled()
        return True

    # ── /draw ─────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "draw",
        description = "Draw a random card.",
    )
    @app_commands.checks.dynamic_cooldown(draw_cooldown)
    @is_registered()
    @defer(ephemeral=True)
    async def draw(self, interaction: discord.Interaction) -> None:
        """
        Draw a single random card.

        Anti-automation may interpose a challenge here: if the player's
        cadence scores above the threshold, the interaction answers with a
        prompt instead, and the draw runs from the view once they clear it.
        Nothing is written and no cooldown is consumed by the challenge
        itself.
        """
        if not self.has_drawable_pool:
            raise DrawPoolUnavailable(self._rules.pool_id)

        user = interaction.user

        challenged, _ = self._detector.should_challenge(user.id)
        if challenged:
            await self._send_challenge(interaction)
            return

        await self._send_draw(interaction)

    # ── Draw Flow ─────────────────────────────────────────────────────────────

    async def _send_draw(self, interaction: discord.Interaction) -> None:
        """
        Run the draw and reply with its result.

        Written as a followup: the command it answers has no result
        message yet to replace.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        user   = interaction.user
        result = await self._draw(user.id)

        self._detector.record(user.id)

        settings = await self._load_settings(user.id)
        view     = self._build_view(result, user.id, settings)
        message  = await interaction.followup.send(
            embed = view.get_embed(),
            view  = view,
            file  = view.get_file(),
        )

        await self._present_draw(interaction, view, result, message, settings)

    async def _present_draw(
        self,
        interaction: discord.Interaction,
        view:        DrawView,
        result:      DrawResult,
        message:     discord.Message | None,
        settings:    PlayerSettings,
    ) -> None:
        """
        Finish off a draw that is already on screen.

        What every way of putting a result up shares: handing the
        controls their message, then the two that may follow it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the result was answered on.
        view : `DrawView`
            The controls on the result.
        result : `DrawResult`
            The completed draw.
        message : `discord.Message` | `None`
            The message the result landed on.
        settings : `PlayerSettings`
            The drawer's preferences, read once for the whole draw.
        """
        view.attach(message)

        await self._maybe_announce_level_up(interaction, result)
        await self._maybe_announce_achievements(interaction, result)
        await self._maybe_broadcast(interaction.user, result, settings)

    async def _draw(self, player_id: PlayerID) -> DrawResult:
        """
        Commit one draw for a player.

        Parameters
        ----------
        player_id : `PlayerID`
            The player drawing.

        Returns
        -------
        `DrawResult`
            The committed draw.
        """
        async with self._bot.api.draw() as service:
            return await service.draw(player_id)

    def _build_view(
        self,
        result:    DrawResult,
        player_id: PlayerID,
        settings:  PlayerSettings,
    ) -> DrawView:
        """
        Build the controls for a result message.

        Parameters
        ----------
        result : `DrawResult`
            The completed draw to render.
        player_id : `PlayerID`
            The player the controls answer to.
        settings : `PlayerSettings`
            The drawer's preferences, read once for the whole draw.

        Returns
        -------
        `DrawView`
            The view. Whoever puts it on screen calls `DrawView.attach`
            with the message it landed on.
        """
        display = self._display

        return DrawView(
            icons      = self._bot.icons,
            result     = result,
            reveal     = display.reveal,
            colors     = display.colors,
            player_id  = player_id,
            on_discard = self._discard_draw,
            reveals    = settings.is_enabled(Setting.DRAW_REVEALS),
            images     = settings.is_enabled(Setting.DRAW_IMAGES),
            confirm    = settings.is_enabled(Setting.CONFIRM_DISCARDS),
        )

    async def _load_settings(self, player_id: PlayerID) -> PlayerSettings:
        """
        Read the drawer's preferences, once, for the whole draw.

        Three of them are read while a result is put on screen, in
        three different places, and this is the one query that answers
        all three. Under the one-row schema it is one row read whether
        it resolves three settings or every one of them.

        Parameters
        ----------
        player_id : `PlayerID`
            The player drawing.

        Returns
        -------
        `PlayerSettings`
            Every setting resolved, defaults filled in.
        """
        async with self._bot.api.settings() as service:
            return await service.load(player_id)

    async def _maybe_broadcast(
        self,
        user:     discord.User,
        result:   DrawResult,
        settings: PlayerSettings,
    ) -> None:
        """
        Announce the pull if it was rare enough and the player allows
        it.

        The rarity gate is asked first. A player who left broadcasts
        on is still only announced for a pull this client would have
        announced anyway, and switching them off takes the player out
        of the channel entirely.

        Parameters
        ----------
        user : `discord.User`
            The player who drew.
        result : `DrawResult`
            The completed draw.
        settings : `PlayerSettings`
            The drawer's preferences, read once for the whole draw.
        """
        if not self._broadcast.is_eligible(result):
            return

        if not settings.is_enabled(Setting.DRAW_BROADCAST):
            return

        await self._broadcast.send(user=user, result=result)

    async def _maybe_announce_level_up(
        self,
        interaction: discord.Interaction,
        result:      DrawResult,
    ) -> None:
        """
        Follow the reveal with a level-up message, if the draw earned
        one.

        Its own message rather than a field on the reveal. The reveal
        is about the card, and a player who crossed a level while
        drawing it should see that said once, plainly.

        `result.level_up` is already None for a player who switched
        the message off, so nothing is read here to decide that. The
        two targets that do send one differ in where it lands, which
        `result.level_up_target` carries up from the draw.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the reveal was answered on.
        result : `DrawResult`
            The completed draw.
        """
        grant = result.level_up

        if grant is None:
            return

        await notify(
            interaction,
            embed  = LevelUpEmbed(self._bot.icons, grant),
            target = result.level_up_target,
        )

    async def _maybe_announce_achievements(
        self,
        interaction: discord.Interaction,
        result:      DrawResult,
    ) -> None:
        """
        Follow the reveal with whatever the draw earned.

        Runs after the player has their card, which is the whole
        reason evaluation is not part of the draw: the counters were
        written in the draw's own transaction, so a failure here costs
        a delay and not an achievement. The player's next draw
        evaluates the same candidates and earns the same thing.

        Failures are logged and swallowed for that reason. A draw that
        worked must not be reported as broken because the news about it
        could not be worked out.

        The target is read only once something has been earned, so the
        draws that earn nothing pay nothing for the setting.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the reveal was answered on.
        result : `DrawResult`
            The completed draw.
        """
        card = result.roll.card

        event = AchievementEvent.for_draw(
            card.rarity,
            card.pokedex,
            card_id   = card.id,
            at        = result.drawn_at,
            duplicate = result.is_duplicate_print,
        )

        try:
            earned = await self._evaluate_achievements(
                interaction.user.id,
                event,
            )
        except Exception:
            LOG.exception(
                "Evaluating achievements after a draw of %s failed for %s "
                "(%s).",
                card.id,
                interaction.user.name,
                interaction.user.id,
            )
            return

        if not earned:
            return

        target = await self._achievement_target(interaction.user.id)

        await notify(
            interaction,
            embed  = AchievementsEarnedEmbed(self._bot.icons, earned),
            target = target,
        )

    async def _achievement_target(
        self,
        player_id: PlayerID,
    ) -> NotifyTarget:
        """
        Read where a player wants to hear about what they earned.

        Its own session, like the evaluation above it: a setting that
        cannot be read must not take the draw with it, and the
        default is the same answer a player who never chose gets.

        Parameters
        ----------
        player_id : `PlayerID`
            The player who drew.

        Returns
        -------
        `NotifyTarget`
            Their choice, or the default if the read failed.
        """
        try:
            async with self._bot.api.settings() as service:
                return await service.get_notify_target(
                    player_id,
                    Setting.ACHIEVEMENT_NOTIFICATIONS,
                )
        except Exception:
            LOG.exception(
                "Reading the achievement target failed for %s.",
                player_id,
            )
            return Setting.ACHIEVEMENT_NOTIFICATIONS.default

    async def _evaluate_achievements(
        self,
        player_id: PlayerID,
        event:     AchievementEvent,
    ) -> list[AchievementDefinition]:
        """
        Record what one event earned a player, over its own session.

        Its own transaction, separate from the draw's, so an
        achievement that cannot be written does not take the draw with
        it.

        Parameters
        ----------
        player_id : `PlayerID`
            The player who drew.
        event : `AchievementEvent`
            What the draw moved.

        Returns
        -------
        `list[AchievementDefinition]`
            What was earned, which is nothing while achievements are
            switched off.
        """
        async with self._bot.api.achievements() as service:
            return await service.evaluate(player_id, event)

    # ── Discard Flow ──────────────────────────────────────────────────────────

    async def _discard_draw(
        self,
        interaction: discord.Interaction,
        result:      DrawResult,
    ) -> discord.Embed:
        """
        Pay a player for the draw they just threw away.

        Answers with the embed rather than sending it. `DrawView` puts it
        on the result's own message, which is what leaves no message still
        offering to discard a copy that is already gone.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The button-click interaction that discarded.
        result : `DrawResult`
            The draw being thrown away.

        Returns
        -------
        `discord.Embed`
            What the discard paid, or an internal error when the copy
            could not be thrown away.
        """
        user    = interaction.user
        copy_id = result.copy.id

        try:
            outcome = await self._discard(user.id, copy_id)
        except Exception:
            # The copy is either still theirs or already gone, and the
            # session rolled back either way. Say so on the message
            # rather than leaving a dead button on screen.
            LOG.exception(
                "Discard of copy %s failed for %s (%s).",
                copy_id,
                user.name,
                user.id,
            )
            return UnexpectedErrorEmbed(self._bot.icons)

        return DiscardedDrawEmbed(self._bot.icons, result.card, outcome)

    async def _discard(
        self,
        player_id: PlayerID,
        copy_id:   CopyID,
    ) -> DiscardOutcome:
        """
        Commit one discard for a player.

        Parameters
        ----------
        player_id : `PlayerID`
            The player discarding.
        copy_id : `CopyID`
            The copy to throw away.

        Returns
        -------
        `DiscardOutcome`
            What the discard paid.
        """
        async with self._bot.api.draw() as service:
            return await service.discard(player_id, copy_id)

    # ── Challenge Flow ────────────────────────────────────────────────────────

    async def _send_challenge(self, interaction: discord.Interaction) -> None:
        """
        Answer with an anti-automation challenge instead of a draw.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        """
        view = self._build_challenge(interaction.user.id)

        await interaction.followup.send(
            embed     = view.get_embed(),
            view      = view,
            ephemeral = True,
        )

    def _build_challenge(self, player_id: PlayerID) -> ChallengeView:
        """
        Issue a challenge and build the prompt for it.

        Parameters
        ----------
        player_id : `PlayerID`
            The player being questioned.

        Returns
        -------
        `ChallengeView`
            The prompt, whose pass runs the draw in place.
        """
        return ChallengeView(
            icons       = self._bot.icons,
            registry    = self._challenges,
            challenge   = self._challenges.issue(player_id),
            on_verified = self._complete_challenged_draw,
        )

    async def _complete_challenged_draw(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Run the draw a player just unlocked by passing a challenge.

        Replaces the prompt with the result rather than sending a second
        message, so the player ends up with exactly what an unchallenged
        draw would have given them.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The button interaction that answered correctly.
        """
        user = interaction.user
        self._detector.pass_challenge(user.id)

        try:
            result = await self._draw(user.id)
        except Exception:
            # The challenge was passed but the draw failed. Report it
            # through the cog's normal path rather than leaving the prompt
            # on screen with no explanation.
            LOG.exception(
                "Draw failed after a passed challenge for %s (%s).",
                user.name,
                user.id,
            )
            await interaction.response.edit_message(
                embed = UnexpectedErrorEmbed(self._bot.icons),
                view  = None,
            )
            return

        self._detector.record(user.id)

        settings = await self._load_settings(user.id)
        view     = self._build_view(result, user.id, settings)

        await interaction.response.edit_message(
            embed       = view.get_embed(),
            view        = view,
            attachments = view.get_attachments(),
        )

        await self._present_draw(
            interaction,
            view,
            result,
            interaction.message,
            settings,
        )

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        `bot.handler` carries the whole of it, including why an error
        this cog does not recognise still has to be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
