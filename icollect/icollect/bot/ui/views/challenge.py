from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from bot.embeds import (
    DrawChallengeEmbed,
    ChallengeFailedEmbed,
)

from .base import BaseView
from ..buttons import ChallengeButton

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from discord import (
        Interaction,
        Embed,
    )
    from lib.enums import PokeBall
    from bot.icons import IconRegistry
    from api.draw import (
        ChallengeRegistry,
        Challenge,
    )


__all__ = (
    "ChallengeView",
)


LOG = logging.getLogger(__name__)


# What the view does once a player proves they are human: run the draw and
# take over the message. Supplied by the cog, which owns the service.
type OnVerified = Callable[["Interaction"], "Awaitable[None]"]


class ChallengeView(BaseView):
    """
    The buttons for an anti-automation challenge.

    Completes the draw in place
    ---------------------------
    A passed challenge runs the draw and replaces this message with the
    result, rather than telling the player to run `/draw` again. Making
    them re-issue the command would mean a second cooldown tick and a
    second chance to be challenged, so an honest player who passed would
    be punished for having been suspected.

    Adjudication is not here
    ------------------------
    This view renders options and reports which one was pressed.
    `ChallengeRegistry` holds the answer and decides. That split is what
    keeps the security-relevant half — which button was correct, how many
    attempts remain, whether the window closed — testable without a
    Discord interaction, and keeps the answer out of the component payload.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        registry:   ChallengeRegistry,
        challenge:  Challenge,
        on_verified: OnVerified,
    ) -> None:
        super().__init__(timeout=challenge.seconds_left)

        self._icons       = icons
        self._registry    = registry
        self._challenge   = challenge
        self._on_verified = on_verified

        for option in challenge.options:
            self.add_item(ChallengeButton(icons, option, self.answer))

    # ── Rendering ─────────────────────────────────────────────────────────────

    def get_embed(self) -> Embed:
        """
        Build the prompt embed for the current challenge state.

        Returns
        -------
        `Embed`
            The challenge prompt, reflecting the attempts still left.
        """
        return DrawChallengeEmbed(self._icons, self._challenge)

    # ── Guards ────────────────────────────────────────────────────────────────

    async def interaction_check(self, interaction: Interaction) -> bool:
        """
        Allow only the challenged player to answer.

        Parameters
        ----------
        interaction : `Interaction`
            The component interaction to check.

        Returns
        -------
        `bool`
            True for the challenged player; anyone else is refused. Without
            this a second account could answer the first's challenge, which
            defeats the entire mechanism.
        """
        if interaction.user.id == self._challenge.player_id:
            return True

        await interaction.response.send_message(
            "That check isn't yours to answer.",
            ephemeral = True,
        )
        return False

    # ── Actions ───────────────────────────────────────────────────────────────

    async def answer(
        self,
        interaction: Interaction,
        option:      PokeBall,
    ) -> None:
        """
        Submit the pressed option for adjudication.

        Parameters
        ----------
        interaction : `Interaction`
            The button-click interaction.
        option : `PokeBall`
            The icon that was pressed.
        """
        verdict = self._registry.answer(self._challenge.player_id, option)

        if verdict is True:
            await self._pass(interaction)
            return

        if verdict is None:
            await self._retry(interaction)
            return

        await self._fail(interaction)

    async def _pass(self, interaction: Interaction) -> None:
        """
        Clear the challenge and hand off to the draw.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that answered correctly.
        """
        self.clear_items()
        self.stop()
        await self._on_verified(interaction)

    async def _retry(self, interaction: Interaction) -> None:
        """
        Re-render the prompt with one fewer attempt remaining.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that answered wrongly.
        """
        await interaction.response.edit_message(embed=self.get_embed(), view=self)

    async def _fail(self, interaction: Interaction) -> None:
        """
        Close the challenge out as failed.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction that used the last attempt.
        """
        self.clear_items()
        self.stop()

        LOG.info(
            "Player %s failed an anti-automation challenge — draw cancelled.",
            self._challenge.player_id,
        )
        await interaction.response.edit_message(
            embed = ChallengeFailedEmbed(self._icons),
            view  = self,
        )

    async def on_timeout(self) -> None:
        """
        Abandon an unanswered challenge.

        Clears it from the registry so the player's next `/draw` is not
        adjudicated against a prompt they never saw the end of. The message
        is left as-is: editing it needs an interaction, and a timeout has
        none.
        """
        self._registry.cancel(self._challenge.player_id)
        self.clear_items()

        LOG.debug(
            "Anti-automation challenge for player %s timed out.",
            self._challenge.player_id,
        )
