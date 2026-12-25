from __future__ import annotations
from typing import TYPE_CHECKING
from functools import partial
import logging

from discord.ext import commands
from discord import app_commands, ui
import discord

from bot.handler import handle_command_error
from bot.features import (
    extension_enabled,
    ExtensionGate,
)
from bot.embeds import (
    WishlistUnavailableEmbed,
    resolve_error_embed,
    WishlistFullEmbed,
    WishUpdatedEmbed,
    WishlistEmbed,
)
from bot.checks import (
    requires_extension,
    requires_unlock,
    resolve_status,
    is_registered,
    status_error,
    check_unlock,
    defer,
)
from bot.utils import respond
from bot.ui import (
    WishPrintModal,
    WishlistButton,
    ProfileEntry,
)

from api.accounts import AccountStatus

from lib.enums import (
    Setting,
    Unlock,
)

from api.wishlist import (
    WishlistFullError,
    WishlistService,
)
from bot.ui import WishlistView

if TYPE_CHECKING:
    from lib.types import (
        PlayerID,
        PrintID,
    )
    from api.content import Card
    from bot.client import BotClient
    from .config import WishlistCogConfig
    from api.wishlist import WishlistSnapshot


__all__ = (
    "COG_NAME",
    "WishlistCommands",
)


LOG = logging.getLogger(__name__)


# The cog's registered name, which is how the catalog and the profile
# reach this extension without importing it. Copying
# `draw.cooldown.COG_NAME`: a constant rather than a literal at each
# call site, so a rename is one edit and the tests assert it.
COG_NAME = "wishlist"

# The catalog's registered name, which is how the page opens a card
# without importing it. The catalog declares no `name=`, so discord.py
# registers it under its class name. The reverse of the handle the
# catalog holds on this cog.
CATALOG_COG = "CatalogCommands"

# The profile's registered name, which is how the page's Back button
# returns to it without importing it. The reverse of the handle the
# profile holds on this cog to ask it for `profile_entry`.
PROFILE_COG = "profile"


class WishlistCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "The cards a player is looking for",
):
    """
    Commands for viewing a player's wishlist.

    Commands
    --------
    `/wishlist [user]`

    Context Menus
    -------------
    `View Wishlist`

    Two entry points, one renderer
    -------------------------------
    `/wishlist` and the context menu both resolve a target and hand it
    to `_show`, the shape `ProfileCommands` uses for its three. The
    profile's button will be the third and goes through the same
    method.

    The context menu is built in `setup` and reaches this cog by two of
    its members: `view_wishlist` is its callback and
    `cog_app_command_error` is its error handler. Neither the cog's
    `interaction_check` nor its error handler apply to a menu on their
    own, which is why the callback carries `requires_extension` and
    why the handler is attached by hand. See `context_menu.py`.

    Every guard is about the invoker
    --------------------------------
    `is_registered` resolves `interaction.user` and nothing else, so an
    unregistered user cannot read anybody's wishlist, their own
    included. `requires_unlock` resolves the same user, so a player
    below the level `leveling.yml` puts `wishlist` at cannot read one
    either. Whether the *target* has one to show is a property of the
    target: `WishlistService.load` answers for any Discord ID, and
    `_show` renders `WishlistUnavailableEmbed` when there is nothing to
    display.

    The unlock gates the feature rather than the writing half of it.
    Reading somebody else's list is the point of wishlists, so a player
    who has not earned the feature gets neither side of it; the
    alternative was a player able to browse a feature they cannot use.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: WishlistCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /wishlist ─────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "wishlist",
        description = "View a player's wishlist.",
    )
    @app_commands.describe(user="The player to view. Defaults to you.")
    @requires_unlock(Unlock.WISHLIST)
    @is_registered()
    @defer(ephemeral=True)
    async def wishlist(
        self,
        interaction: discord.Interaction,
        user:        discord.User | None = None,
    ) -> None:
        """
        View a player's wishlist, or your own when no player is given.
        """
        target  = user if user is not None else interaction.user
        is_self = target.id == interaction.user.id

        await self._show(interaction, target, is_self=is_self)

    # ── Context Menu ──────────────────────────────────────────────────────────

    @requires_unlock(Unlock.WISHLIST)
    @is_registered()
    @defer(ephemeral=True)
    @requires_extension(__name__)
    async def view_wishlist(
        self,
        interaction: discord.Interaction,
        user:        discord.Member | discord.User,
    ) -> None:
        """
        Show a player's wishlist, from the user context menu.

        Not a command. `build_wishlist_menu` wraps this in an
        `app_commands.ContextMenu`, which reads the checks these
        decorators leave on the function.

        `requires_extension` is innermost, so it runs first: the
        checks run in the order they were appended, and a refusal
        from a disabled extension should not cost a deferral. That
        also puts the guards in the same order a slash command gets
        them, where the cog's `interaction_check` runs ahead of
        `@defer`.
        """
        is_self = user.id == interaction.user.id
        await self._show(interaction, user, is_self=is_self)

    # ── Components For Other Extensions ───────────────────────────────────────

    def card_items(self, card: Card) -> list[ui.Item]:
        """
        The wishlist controls for one card, or nothing.

        What `CardInfoPage.build_items` extends its list with. The
        catalog holds the handle and calls this; it does not know the
        label, the icon, the `UNWISHABLE` rule or the account check,
        all of which stay here where one suite covers them.

        Returns nothing when the extension is switched off, or when
        every print of the card is `UNWISHABLE`. A card nobody may wish
        for gets no button rather than a button that always refuses.

        Parameters
        ----------
        card : `Card`
            The card whose page is being built.

        Returns
        -------
        `list[ui.Item]`
            The controls to add, or an empty list.
        """
        if not self._enabled:
            return []

        if not WishlistService.wishable_prints(card):
            return []

        return [
            WishlistButton(
                icons    = self._bot.icons,
                card     = card,
                on_click = self._open_modal,
            ),
        ]

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        The wishlist's option on a profile, or None.

        Satisfies `ProfileSection` structurally; this package never
        imports the profile to say so.

        Returns an option whoever the profile belongs to, because a
        wishlist is public to registered players and reading somebody
        else's is the point of the feature. `is_self` only decides the
        wording: settings is the section that refuses on it, and the
        hub passes the same fact to everyone.

        The target is closed over rather than read from the pick. A
        profile can be somebody else's, the option has to open their
        wishlist rather than the viewer's, and `ProfileEntry` hands
        back the interaction alone.

        Parameters
        ----------
        target_id : `PlayerID`
            The player whose profile is being rendered, and whose
            wishlist the option opens.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `ProfileEntry` | `None`
            The option, or None while the extension is switched off.
        """
        if not self._enabled:
            return None

        whose   = "you" if is_self else "they"
        on_pick = partial(self._open_from_profile, target_id=target_id)

        return ProfileEntry(
            label    = "Wishlist",
            summary  = f"The cards {whose} want, and who has them",
            icon     = "star",
            on_click = on_pick,
        )

    async def _open_from_profile(
        self,
        interaction: discord.Interaction,
        target_id:   PlayerID,
    ) -> None:
        """
        Show the profile target's wishlist, from the profile.

        A fourth entry point onto `_show`, which is why both guards are
        repeated here: a component carries no check decorators, and
        the profile's own `is_registered` gated the profile rather
        than this. The unlock runs second, because `check_unlock` reads a
        progression and the reconcile inside that read has a foreign
        key an unregistered ID cannot satisfy.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        target_id : `PlayerID`
            The player whose wishlist to open.
        """
        user   = interaction.user
        status = await resolve_status(self._bot, user.id)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, self._bot.icons, user)
            await respond(interaction, embed=embed)
            return

        if not await check_unlock(interaction, Unlock.WISHLIST):
            return

        target  = await self._resolve_user(target_id)
        is_self = int(target_id) == user.id

        await self._show(interaction, target, is_self=is_self)

    async def _resolve_user(self, player_id: PlayerID):
        """
        Fetch the Discord user behind an ID, for the embed's name and
        avatar.

        The profile button carries an ID rather than a user object,
        because `ProfileSection` is one signature for five features
        and an ID is the least any of them needs.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to resolve.

        Returns
        -------
        The user, from the client's cache where possible.
        """
        bot  = self._bot
        user = bot.get_user(int(player_id))

        if user is None:
            user = await bot.fetch_user(int(player_id))

        return user

    @property
    def _enabled(self) -> bool:
        """
        Whether the extension's switch is currently on.

        Read live rather than captured, because the admin panel flips
        it on the loaded config at runtime.
        """
        return self._config.enabled

    async def _open_modal(
        self,
        interaction: discord.Interaction,
        card:        Card,
    ) -> None:
        """
        Check the invoker's account and unlock, then open the print
        picker.

        Both checks happen here rather than when the button is built,
        because `Page.build_items` is synchronous and can read neither
        a status nor a progression. `resolve_status` answers from the
        accounts extension's shared cache without opening a session on
        a hit, so the account half of it usually costs nothing. The
        catalog therefore shows the button to a player who has not
        unlocked wishlists, and the refusal arrives on the click.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer.
        card : `Card`
            The card the button belongs to.
        """
        user   = interaction.user
        status = await resolve_status(self._bot, user.id)

        if status is not AccountStatus.ACTIVE:
            error = await status_error(interaction, status)
            embed = resolve_error_embed(error, self._bot.icons, user)
            await respond(interaction, embed=embed)
            return

        if not await check_unlock(interaction, Unlock.WISHLIST):
            return

        async with self._bot.api.wishlist() as service:
            wished = await service.wished_prints(user.id, card)

        modal = WishPrintModal(
            card_name = card.name,
            prints    = WishlistService.wishable_prints(card),
            wished    = wished,
            on_submit = self._submit_for(card),
        )
        await interaction.response.send_modal(modal)

    def _submit_for(self, card: Card):
        """
        Bind a card to the modal's submit handler.

        The modal reports which prints were ticked and nothing about
        which card they belong to, so the card is captured here rather
        than parsed back out of the print IDs.

        Parameters
        ----------
        card : `Card`
            The card being reconciled.

        Returns
        -------
        The coroutine function the modal calls on submit.
        """
        async def submit(
            interaction: discord.Interaction,
            chosen:      list[PrintID],
        ) -> None:
            await self._apply(interaction, card, chosen)

        return submit

    async def _apply(
        self,
        interaction: discord.Interaction,
        card:        Card,
        chosen:      list[PrintID],
    ) -> None:
        """
        Write a reconciled card and report what it left behind.

        A refusal is caught here rather than raised past the modal:
        `Modal.on_error` is not the cog's handler, so an uncaught
        `WishlistFullError` would render as an internal error instead
        of as the refusal the player should read.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submit to answer.
        card : `Card`
            The card being reconciled.
        chosen : `list[PrintID]`
            The prints the player ticked.
        """
        icons = self._bot.icons
        user  = interaction.user

        try:
            async with self._bot.api.wishlist() as service:
                await service.set_card_wishes(user.id, card, chosen)
                total = await service.count_wishes(user.id)
                cap   = service.effective_cap(user.id)
        except WishlistFullError as error:
            await respond(interaction, embed=WishlistFullEmbed(icons, error))
            return

        LOG.debug(
            "User %s (%s) now wants %d print(s) of %s",
            user.name,
            user.id,
            len(chosen),
            card.id,
        )
        await respond(
            interaction,
            embed = WishUpdatedEmbed(icons, card, len(chosen), total, cap),
        )

    # ── Rendering ─────────────────────────────────────────────────────────────

    async def _show(
        self,
        interaction: discord.Interaction,
        target:      discord.User | discord.Member,
        *,
        is_self:     bool,
    ) -> None:
        """
        Load the target's wishlist and answer the interaction with it.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer. Already deferred.
        target : `discord.User` | `discord.Member`
            The player the wishlist belongs to.
        is_self : `bool`
            Whether the target is the invoker, which decides the
            wording rather than the content, and whether the target's
            own privacy setting is read at all.
        """
        # The commands arrive deferred and the profile button does
        # not. `show_page` only ever edits, so an ephemeral deferral
        # is what opens the list beside the profile rather than over
        # it.
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        player_id = target.id
        icons     = self._bot.icons

        # Read before the wishlist is, so a reader the owner has shut
        # out costs one query instead of the whole list. A closed
        # wishlist reads as an unavailable one, for the reason
        # `WishlistUnavailableEmbed` states: nothing a player can run
        # should tell them which refusal they got.
        if not is_self and not await self._shares_wishlist(player_id):
            await respond(
                interaction,
                embed = WishlistUnavailableEmbed(icons, target),
            )
            return

        snapshot = await self._load(player_id)

        if not snapshot.is_available:
            await respond(
                interaction,
                embed = WishlistUnavailableEmbed(icons, target),
            )
            return

        if not is_self:
            await respond(
                interaction,
                embed = WishlistEmbed(icons, snapshot, target, is_self=False),
            )
            return

        # Only the owner gets controls: one writes and two navigate.
        view = WishlistView(
            self._bot.api.wishlist,
            icons,
            snapshot,
            target,
            self._open_card_page,
            self._back_to_profile,
        )
        await view.show_page(interaction)

    async def _open_card_page(
        self,
        interaction: discord.Interaction,
        card:        Card,
    ) -> None:
        """
        Open a wished card's catalog page, from the wishlist's select.

        Resolves the catalog by cog name rather than importing it, the
        same way the catalog reaches this extension. A catalog that is
        not loaded falls back to the print picker, so the select still
        gets the player to somewhere they can drop the wish.

        A catalog switched off falls back the same way. `ExtensionGate`
        only reaches commands, and this is a button, so the switch has
        to be read here or a closed catalog would still open pages.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        card : `Card`
            The card behind the picked wish.
        """
        config  = self._bot.app_config
        catalog = self._bot.get_cog(CATALOG_COG)

        if catalog is None or not extension_enabled(config, "catalog"):
            LOG.debug("Catalog unavailable; opening the print picker")
            await self._open_modal(interaction, card)
            return

        await catalog.open_card(interaction, card)

    async def _back_to_profile(
        self,
        interaction: discord.Interaction,
    ) -> None:
        """
        Reopen the viewer's profile, from the page's Back button.

        Resolves the profile by cog name rather than importing it, the
        same way the page reaches the catalog, and goes to the viewer's
        own profile: this view is only ever sent to its owner.

        A profile that is not loaded leaves the page on screen rather
        than failing the click, so the only cost of Back without a
        profile behind it is that it does nothing.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, with the profile in place of this
            page.
        """
        profile = self._bot.get_cog(PROFILE_COG)

        if profile is None:
            LOG.debug("Profile cog unavailable; staying on the wishlist")
            await interaction.response.defer()
            return

        user = interaction.user
        await profile.open_profile(interaction, user, is_self=True)

    async def _shares_wishlist(self, player_id: PlayerID) -> bool:
        """
        Whether this player lets another one read their wishlist.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID the wishlist belongs to, never the reader's.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have made
            none.
        """
        async with self._bot.api.settings() as service:
            return await service.is_enabled(player_id, Setting.PUBLIC_WISHLIST)

    async def _load(self, player_id: PlayerID) -> WishlistSnapshot:
        """
        Read one player's wishlist over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read.

        Returns
        -------
        `WishlistSnapshot`
            The target's wishlist, available or not.
        """
        async with self._bot.api.wishlist() as service:
            return await service.load(player_id)

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        Also the context menu's handler, attached by
        `build_wishlist_menu`, so a refusal reads the same whichever
        entry point was used. `bot.handler` carries the rest of it,
        including why an error this cog does not recognise still has to
        be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
