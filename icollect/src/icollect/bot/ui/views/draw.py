from __future__ import annotations
from typing import TYPE_CHECKING
import contextlib

from discord.utils import MISSING
from discord import (
    HTTPException,
    ButtonStyle,
    File,
)

from bot.embeds import (
    DisplayedDrawEmbed,
    HiddenDrawEmbed,
)

from .base import BaseView
from ..buttons import (
    CallbackButton,
    RevealButton,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from discord import (
        Interaction,
        Message,
        Embed,
    )
    from lib.types import PlayerID
    from bot.icons import IconRegistry
    from bot.cogs.draw.config import (
        TierColorsConfig,
        RevealConfig,
    )
    from api.draw import DrawResult


__all__ = (
    "DrawView",
)


# How long the controls stay live, measured from the last press rather
# than from the draw — pressing Reveal buys another window to decide in.
# Short on purpose: a draw is answered within seconds or not at all, and
# what should be left on the channel afterwards is the card, not a row of
# buttons that no longer answer.
VIEW_TIMEOUT = 10.0


# What the view hands back when a player throws a draw away: the
# interaction, and the result being discarded. Supplied by the cog, which
# owns the service, and answered with the embed that takes the result's
# place. The view does the editing rather than the cog, which is what puts
# the payout on the message the card was on.
type OnDiscard = Callable[[Interaction, DrawResult], Awaitable[Embed]]


class DrawView(BaseView):
    """
    The controls attached to a draw result message.

    Starts hidden when the roll was rare enough to earn a mystery reveal,
    otherwise starts open with Discard offered. Reveal state lives here,
    not on `DrawResult` — the result is what happened, the view is how it
    is currently being shown, and the same result rendered twice should be
    able to differ in the second.

    Nothing is offered on a card nobody has seen
    --------------------------------------------
    A hidden result carries Reveal and nothing else. Throwing a card away
    is a decision about the card, so Discard does not appear until the
    reveal has shown them what they drew.

    Only the drawer may use these
    -----------------------------
    `interaction_check` pins the view to the player who drew. Without it
    anyone in the channel could press Reveal on someone else's pull, which
    both spoils it and makes the button a way to interact with a message
    that is not yours — and once Discard is on that message, a way to throw
    away a card that is not theirs either.

    A draw is spent from one place
    ------------------------------
    `/draw` is the only way to draw. The result answers for the card it is
    showing and nothing else, so a player who wants another one issues the
    command again, and the cooldown has a single door to guard.

    Parameters
    ----------
    reveals : `bool`
        Whether a rare pull starts face down. False is the player's
        `DRAW_REVEALS` setting and opens every pull straight away.
    images : `bool`
        Whether either embed carries an image, which is the player's
        `DRAW_IMAGES` setting. Off covers the face-down placeholder as
        well as the revealed artwork: a player who asked for no images
        is not shown a card back, and nothing is uploaded with the
        message for the embed to point at.
    confirm : `bool`
        Whether Discard asks before it throws the card away, which is
        the player's `CONFIRM_DISCARDS` setting. The swap happens on a
        press, so it resets `VIEW_TIMEOUT` the way Reveal does and the
        player answers inside a fresh window rather than the remains
        of the first one.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        result:     DrawResult,
        reveal:     RevealConfig,
        colors:     TierColorsConfig,
        player_id:  PlayerID,
        on_discard: OnDiscard,
        reveals:    bool = True,
        images:     bool = True,
        confirm:    bool = True,
    ) -> None:
        super().__init__(timeout=VIEW_TIMEOUT)

        self._icons      = icons
        self._result     = result
        self._reveal     = reveal
        self._colors     = colors
        self._player_id  = player_id
        self._on_discard = on_discard
        self._images     = images
        self._confirm    = confirm
        self._confirming = False
        self._discarded  = False
        self._message:   Message | None = None

        # The client's rarity gate first, then the player's own
        # preference, so switching reveals off opens a pull this
        # client would have covered and never covers one it would not.
        self._revealed = not (reveals and reveal.covers(result.odds))

        self._discard_button = CallbackButton(
            on_click = self.discard_result,
            emoji    = icons.get_ui("trash"),
            label    = "Discard",
            style    = ButtonStyle.danger,
        )

        self._confirm_button = CallbackButton(
            on_click = self.discard_result,
            emoji    = icons.get_ui("check"),
            label    = "Confirm",
            style    = ButtonStyle.danger,
        )

        self._cancel_button = CallbackButton(
            on_click = self.cancel_discard,
            emoji    = icons.get_ui("x_red"),
            label    = "Cancel",
            style    = ButtonStyle.secondary,
        )

        if self._revealed:
            self.add_item(self._discard_button)
        else:
            self.add_item(RevealButton(icons, self.reveal_result))

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def is_hidden(self) -> bool:
        """Whether the result is still face-down."""
        return not self._revealed

    async def interaction_check(self, interaction: Interaction) -> bool:
        """
        Allow only the drawing player to use these controls.

        Parameters
        ----------
        interaction : `Interaction`
            The component interaction to check.

        Returns
        -------
        `bool`
            True for the drawer. Anyone else gets a quiet ephemeral
            refusal and the component does nothing.
        """
        if interaction.user.id == self._player_id:
            return True

        await interaction.response.send_message(
            "That draw isn't yours.",
            ephemeral = True,
        )
        return False

    # ── Rendering ─────────────────────────────────────────────────────────────

    def get_embed(self) -> Embed:
        """
        Build the embed matching the current reveal state.

        Returns
        -------
        `Embed`
            A `HiddenDrawEmbed` while face-down, otherwise a
            `DisplayedDrawEmbed`.
        """
        if self._revealed:
            return DisplayedDrawEmbed(
                self._icons,
                self._result,
                self._colors,
                self._images,
            )

        return HiddenDrawEmbed(
            self._icons,
            self._result,
            self._reveal,
            self._images,
        )

    def get_file(self) -> File:
        """
        The placeholder attachment for a hidden, local-image reveal.

        Returns
        -------
        `File`
            The attachment, or `MISSING` when the result is already
            revealed, the player switched the images off, or the
            placeholder is a remote URL — none of the three uploads
            anything.
        """
        if self._revealed or not self._images:
            return MISSING

        path = self._reveal.local_path
        if path is None:
            return MISSING

        # `filename` must be the bare name: the embed points at
        # `attachment://<filename>`, and Discord resolves that against the
        # names of the files sent with the same message, not their paths.
        return File(path, filename=path.name)

    def get_attachments(self) -> list[File]:
        """
        The attachment list for editing this view onto a message.

        Returns
        -------
        `list[File]`
            The placeholder on its own, or nothing at all — which is what
            drops whatever the message was carrying before, rather than
            leaving a stale upload attached under the new embed.
        """
        file = self.get_file()
        return [] if file is MISSING else [file]

    # ── Message ───────────────────────────────────────────────────────────────

    def attach(self, message: Message | None) -> None:
        """
        Hold on to the message the controls were put on.

        Called by whoever put them there. The message is what lets the
        timeout take them off again, a window closing bringing no
        interaction with it.

        Parameters
        ----------
        message : `Message` | `None`
            The message the controls sit on. None leaves nothing to edit
            later, so the controls are simply left where they are.
        """
        self._message = message

    # ── Actions ───────────────────────────────────────────────────────────────

    async def reveal_result(self, interaction: Interaction) -> None:
        """
        Reveal the result, swap in the real artwork, and offer Discard.

        Parameters
        ----------
        interaction : `Interaction`
            The button-click interaction that triggered the reveal.
        """
        self._revealed = True
        self.clear_items()
        self.add_item(self._discard_button)

        # `attachments=[]` drops the placeholder upload. Without it the
        # placeholder stays attached to the message and the revealed embed
        # renders its remote artwork above a stale card back.
        await interaction.response.edit_message(
            embed       = self.get_embed(),
            view        = self,
            attachments = [],
        )

    async def discard_result(self, interaction: Interaction) -> None:
        """
        Throw the drawn card away, and show what it paid in its place.

        The last thing this message is for, so the controls come off in
        the same edit: the copy is gone, and a button still offering to
        throw it away would answer nothing.

        A player who asked to be asked gets the confirm pair on the
        first press and the discard on the second. Discarding is the
        one thing on this message that cannot be undone, and the
        ten-second window is short enough that a misclick lands on it.

        Parameters
        ----------
        interaction : `Interaction`
            The button-click interaction that discarded.
        """
        if self._discarded:
            return

        if self._confirm and not self._confirming:
            await self._ask_first(interaction)
            return

        self._discarded = True

        embed = await self._on_discard(interaction, self._result)
        self._close()

        # `attachments=[]` drops a hidden result's placeholder upload. The
        # payout embed carries no image to cover it with.
        await interaction.response.edit_message(
            embed       = embed,
            view        = None,
            attachments = [],
        )

    async def _ask_first(self, interaction: Interaction) -> None:
        """
        Swap Discard for the confirm pair.

        Cancel on the left, as the binder's copy page orders it: the
        way out sits where Discard sat a moment ago, so the button
        under the cursor is the harmless one.

        The embed is left alone: the card is still theirs, and
        re-rendering it would redraw a hidden result face up.

        Parameters
        ----------
        interaction : `Interaction`
            The press that asked to discard.
        """
        self._confirming = True
        self.clear_items()
        self.add_item(self._cancel_button)
        self.add_item(self._confirm_button)

        await interaction.response.edit_message(view=self)

    async def cancel_discard(self, interaction: Interaction) -> None:
        """
        Put Discard back, and keep the card.

        Parameters
        ----------
        interaction : `Interaction`
            The button-click interaction that cancelled.
        """
        self._confirming = False
        self.clear_items()
        self.add_item(self._discard_button)

        await interaction.response.edit_message(view=self)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def _close(self) -> None:
        """Retire the controls."""
        self.clear_items()
        self.stop()

    async def on_timeout(self) -> None:
        """
        Take the controls off the message, showing a hidden card first.

        Buttons that no longer answer are worse than no buttons, so they
        come off rather than being left pressable. A result still
        face-down is turned over in the same edit: the Reveal button is
        about to go, and a card the player never saw is a worse ending
        than one they chose not to discard.

        Only that edit carries an embed. A result already face-up is
        showing the card, and rendering it a second time would change
        nothing on screen.
        """
        hidden         = self.is_hidden
        self._revealed = True
        self._close()

        if self._message is None:
            return

        # The message can be gone by now, deleted or edited past by
        # something else. Nothing to report: the view has stopped either
        # way, so no button on it would have answered.
        with contextlib.suppress(HTTPException):
            await self._message.edit(
                embed       = self.get_embed() if hidden else MISSING,
                view        = None,
                attachments = [] if hidden else MISSING,
            )
