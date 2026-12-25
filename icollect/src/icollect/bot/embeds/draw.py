"""
Draw Embeds
~~~~~~~~~~~
One draw, in the four ways it can be shown: revealed, face down,
discarded for currency, and broadcast to the channel. The challenge
prompt is here too; the two refusals it can end in are `ErrorEmbed`
subclasses in `errors.py`.

Colour comes from the print's tier rather than a fixed blurple, so how
special a pull was is legible before a word of it is read.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

from lib.enums import Currency

if TYPE_CHECKING:
    from discord import User
    from bot.icons import IconRegistry
    from api.content import Card
    from bot.cogs.draw.config import TierColorsConfig, RevealConfig
    from api.draw import (
        DiscardOutcome,
        DrawResult,
        Challenge
    )


__all__ = (
    "BroadcastedDrawEmbed",
    "DiscardedDrawEmbed",
    "DisplayedDrawEmbed",
    "DrawChallengeEmbed",
    "HiddenDrawEmbed",
)

class DisplayedDrawEmbed(Embed):
    """
    The fully revealed result of a single card draw.

    Colour comes from the print's tier rather than a fixed blurple, so
    how special a pull was is legible before a word of it is read.

    Parameters
    ----------
    images : `bool`
        Whether to carry the print's artwork. False is the player's
        `DRAW_IMAGES` setting, and changes nothing else on the embed.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        result: DrawResult,
        colors: TierColorsConfig,
        images: bool = True,
    ) -> None:
        self._icons  = icons
        self._result = result
        self._images = images

        super().__init__(
            description = self._build_description(),
            color       = colors.of(result.tier),
            timestamp   = utils.utcnow(),
        )

        self._set_image()
        self._set_footer()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _set_image(self) -> None:
        """
        Set the embed image to the drawn print's artwork.

        `artwork_url` already falls back to the parent card's art for a
        variant with none of its own, so there is no fallback to write
        here; the previous version did it by hand in three embeds.

        A player who switched the images off gets the same embed
        without one, which is the only thing their setting changes.
        """
        if not self._images:
            return

        artwork = self._result.print.artwork_url
        if artwork:
            self.set_image(url=artwork)

    def _set_footer(self) -> None:
        """Set the footer to the copy's identity — sequence, card, tag."""
        copy = self._result.copy
        card = self._result.card
        self.set_footer(text=f"[#{copy.print_sequence}] • {card.id} • {copy.tag}")

    def _build_description(self) -> str:
        """
        Build the embed description.

        Returns
        -------
        `str`
            The full multi-line embed description.
        """
        return "\n".join((
            "**```Random Draw```**",
            *self._card_lines(),
            *self._earning_lines(),
        ))

    # ── Sections ──────────────────────────────────────────────────────────────

    def _card_lines(self) -> list[str]:
        """
        The card identity block — name, expansion, rarity, binder count.

        Returns
        -------
        `list[str]`
            One line each.
        """
        result = self._result
        card   = result.card
        print_ = result.print

        card_icon = self._icons.get_card(
            card.supertype, card.energy, card.subtypes
        )
        rarity_icon    = self._icons.get_rarity(card.rarity)
        expansion_icon = self._icons.get_expansion(card.expansion_id)
        cards_icon     = self._icons.get_ui("cards")

        card_line = f"**`{card.name}`**"
        if not print_.is_primary:
            card_line += f" *`({print_.variant})`*"

        new_icon = self._icons.get_ui("new_tag") if result.is_new_card else ""

        return [
            f"> - {card_icon}  **Card:** {card_line}",
            f"> - {expansion_icon}  **Expansion:** `{card.expansion.name}`",
            f"> - {rarity_icon}  **Rarity:** `{card.rarity.label}`",
            f"> - {cards_icon}  **In Binder:** `{result.owned_count}` {new_icon}",
        ]

    def _earning_lines(self) -> list[str]:
        """
        One line per currency earned, showing the new balance and the gain.

        Returns
        -------
        `list[str]`
            A line per non-zero currency, or an empty list if the draw paid
            nothing.
        """
        result = self._result
        lines: list[str] = []

        for currency, amount in result.earnings.items():
            if amount <= 0:
                continue
            icon    = self._icons.get_currency(currency)
            balance = result.new_balances.get(currency, amount)
            lines.append(
                f"> - {icon}  **{currency.label}:** "
                f"`{balance}` *`(+{amount})`*"
            )

        return lines


class HiddenDrawEmbed(Embed):
    """
    A draw in its mystery-reveal state — details spoilered, art replaced.

    Gives nothing away
    ------------------
    The previous version spoilered the *text* but still rendered the card's
    energy icon, its rarity icon and its expansion icon in the clear, on
    the same lines. Those three between them identify the pull well enough
    to make the reveal pointless — an expansion icon plus a gold rarity
    icon is the answer. Here every icon on a hidden line is a neutral
    placeholder, and the real ones arrive with the reveal.

    The colour is deliberately fixed rather than the print's tier colour
    for the same reason: a violet embed gives the rarest pull in the game
    away before the player has pressed anything.

    Parameters
    ----------
    images : `bool`
        Whether to carry the face-down placeholder. False is the
        player's `DRAW_IMAGES` setting: a player who switched the
        artwork off is not shown a card back either, and the view
        uploads no attachment for the embed to point at.
    """

    # The neutral stand-in for every identifying icon while hidden.
    MASK_ICON = "eye_off"

    def __init__(
        self,
        icons:  IconRegistry,
        result: DrawResult,
        reveal: RevealConfig,
        images: bool = True,
    ) -> None:
        self._icons  = icons
        self._result = result
        self._reveal = reveal

        super().__init__(
            description = self._build_description(),
            color       = Color.dark_grey(),
            timestamp   = utils.utcnow(),
        )

        if images:
            self.set_image(url=reveal.attachment_url)

        self.set_footer(text="Press Reveal to see your card")

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _spoiler(text: str) -> str:
        """
        Wrap text in Discord spoiler markup.

        Parameters
        ----------
        text : `str`
            The text to hide.

        Returns
        -------
        `str`
            The spoiler-wrapped text.
        """
        return f"||{text}||"

    @property
    def _mask(self):
        """The neutral icon standing in for every identifying one."""
        return self._icons.get_ui(self.MASK_ICON)

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """
        Build the embed description, with everything identifying hidden.

        Returns
        -------
        `str`
            The full multi-line embed description.
        """
        return "\n".join((
            "**```Reveal Draw```**",
            *self._card_lines(),
            *self._earning_lines(),
        ))

    def _card_lines(self) -> list[str]:
        """
        The card identity block, spoilered and un-iconed.

        Returns
        -------
        `list[str]`
            One line each.
        """
        result = self._result
        card   = result.card
        print_ = result.print
        mask   = self._mask

        card_line = self._spoiler(f"**`{card.name}`**")
        if not print_.is_primary:
            card_line += f" {self._spoiler(f'*`({print_.variant})`*')}"

        return [
            f"> - {mask}  **Card:** {card_line}",
            f"> - {mask}  **Expansion:** {self._spoiler(f'`{card.expansion.name}`')}",
            f"> - {mask}  **Rarity:** {self._spoiler(f'`{card.rarity.label}`')}",
            f"> - {mask}  **In Binder:** {self._spoiler(f'`{result.owned_count}`')}",
        ]

    def _earning_lines(self) -> list[str]:
        """
        One spoilered line per currency earned.

        The currency icons stay visible: what a draw paid does not identify
        the card, and hiding them too would leave a column of question
        marks with no information at all.

        Returns
        -------
        `list[str]`
            A line per non-zero currency.
        """
        result = self._result
        lines: list[str] = []

        for currency, amount in result.earnings.items():
            if amount <= 0:
                continue
            icon    = self._icons.get_currency(currency)
            balance = result.new_balances.get(currency, amount)
            lines.append(
                f"> - {icon}  **{currency.label}:** "
                f"{self._spoiler(f'`{balance}` *`(+{amount})`*')}"
            )

        return lines


class DiscardedDrawEmbed(Embed):
    """
    Confirms a card was thrown away, and what it paid.

    On a draw it replaces the result embed rather than following it.
    The card is gone, and leaving its artwork on screen beside the
    payout reads as though the player came away with both.

    Takes the card rather than the draw it came from, because the
    binder discards a copy that was drawn however long ago and there
    is no `DrawResult` left to name it by.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        card:    Card,
        outcome: DiscardOutcome,
    ) -> None:
        trash = icons.get_ui("trash")
        coin  = icons.get_currency(Currency.COIN)

        description = (
            "**```Card Discarded```**\n"
            f"> - {trash}  **Thrown Away:** **`{card.name}`**\n"
            f"> - {coin}  **{Currency.COIN.label}:** "
            f"`{outcome.balance}` *`(+{outcome.coins})`*"
        )

        super().__init__(
            description = description,
            color       = Color.dark_grey(),
            timestamp   = utils.utcnow(),
        )


class BroadcastedDrawEmbed(Embed):
    """
    Public announcement for a very rare draw.

    Posted to the configured broadcast channel, so it names the player.
    Carries no copy tag: the tag is how its owner addresses a card in their
    own collection, and publishing it in a channel anyone can read serves
    no one.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        user:   User,
        result: DrawResult,
        colors: TierColorsConfig,
    ) -> None:
        self._icons  = icons
        self._user   = user
        self._result = result

        super().__init__(
            description = self._build_description(),
            color       = colors.of(result.tier),
            timestamp   = utils.utcnow(),
        )

        artwork = result.print.artwork_url
        if artwork:
            self.set_image(url=artwork)

        self.set_footer(text=f"[#{result.copy.print_sequence}] • {result.card.id}")

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """
        Build the announcement body.

        Returns
        -------
        `str`
            The full multi-line embed description.
        """
        result = self._result
        card   = result.card
        print_ = result.print

        card_icon = self._icons.get_card(
            card.supertype, card.energy, card.subtypes
        )
        rarity_icon    = self._icons.get_rarity(card.rarity)
        expansion_icon = self._icons.get_expansion(card.expansion_id)

        card_line = f"**`{card.name}`**"
        if not print_.is_primary:
            # `variant` is the label itself, a plain string. The previous
            # version read `variant.label`, which is an attribute a str does
            # not have — every broadcast of a variant pull raised here.
            card_line += f" *`({print_.variant})`*"

        return "\n".join((
            "**```🎉  Rare Pull!  🎉```**",
            f"**{self._user.mention} just drew:**",
            f"> - {card_icon}  **Card:** {card_line}",
            f"> - {expansion_icon}  **Expansion:** `{card.expansion.name}`",
            f"> - {rarity_icon}  **Rarity:** `{card.rarity.label}`",
            f"> - -# Odds: `1 in {self._odds_denominator()}`",
        ))

    def _odds_denominator(self) -> str:
        """
        The pull's odds as a readable "1 in N".

        Parameters
        ----------
        None

        Returns
        -------
        `str`
            The denominator, thousands-separated, or ``"?"`` when the odds
            are unknown — a granted print rather than a rolled one.
        """
        odds = self._result.odds
        if odds <= 0:
            return "?"
        return f"{round(1 / odds):,}"


class DrawChallengeEmbed(Embed):
    """
    Asks a player to prove they are not a script before their draw runs.

    Deliberately not an accusation. The detector fires on cadence, which a
    fast, dedicated human can produce honestly, so the copy explains what
    is being asked and does not suggest wrongdoing — a real player seeing
    this has done nothing wrong and should not be made to feel otherwise.

    The prompt names the icon to press in text, and the buttons carry the
    icons. That asymmetry is the test: matching a word to a picture is
    trivial for a person reading the message and requires real work for a
    client that is only parsing components.
    """

    def __init__(
        self,
        icons:     IconRegistry,
        challenge: Challenge,
    ) -> None:
        self._icons     = icons
        self._challenge = challenge

        super().__init__(
            description = self._build_description(),
            color       = Color.orange(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        """
        Build the prompt.

        Returns
        -------
        `str`
            The full multi-line embed description.
        """
        shield   = self._icons.get_ui("check_green")  # "shield_check" was never a defined icon
        answer   = self._label(self._challenge.answer.value)
        attempts = self._challenge.remaining
        seconds  = int(self._challenge.seconds_left)

        return "\n".join((
            "**```Quick Check```**",
            f"> {shield}  Before this draw goes through, tap the "
            f"**{answer}** below.",
            "",
            f"> -# {attempts} attempt(s) and {seconds}s to answer. Nothing "
            f"has been spent — a cancelled check costs you no draw.",
        ))

    @staticmethod
    def _label(value: str) -> str:
        """
        Render an icon's enum value as prose.

        Parameters
        ----------
        value : `str`
            The `PokeBall` value, e.g. ``"great_ball"``.

        Returns
        -------
        `str`
            e.g. ``"Great Ball"``.
        """
        return value.replace("_", " ").title()
