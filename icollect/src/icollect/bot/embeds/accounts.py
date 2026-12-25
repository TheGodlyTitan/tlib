"""
Account Embeds
~~~~~~~~~~~~~~
What a player is told about the state of their own account: the four
confirmations an account lifecycle produces, and the four refusals that
name a player or quote a status.

The refusals whose wording never changes — registration closed,
restoration closed, deletion closed, deletion cancelled — are
`ErrorEmbed` subclasses in `errors.py` instead.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.accounts import AccountStatus


__all__ = (
    "AccountRegisteredEmbed",
    "AlreadyRegisteredEmbed",
    "AccountRestoredEmbed",
    "RestoreRequiredEmbed",
    "AccountDeletedEmbed",
    "StatusMismatchEmbed",
    "AccountBannedEmbed",
    "NotRegisteredEmbed",
)


# ── Lifecycle ───────────────────────────────────────────────────────

class AccountRegisteredEmbed(Embed):
    """
    Displayed when a player successfully registers for the first time.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        username:   str,
        avatar_url: str,
    ) -> None:
        self._icons      = icons
        self._username   = username
        self._avatar_url = avatar_url

        draw_icon       = icons.get_ui("image_plus")
        binder_icon     = icons.get_ui("book_image")
        catalog_icon    = icons.get_ui("archive")
        market_icon     = icons.get_ui("store")

        description = (
            "**```Welcome```**\n"
            "> You've joined the card collecting community — "
            "your journey starts here.\n\n"
            "**```What can you do?```**\n"
            f"> - {draw_icon}  `/draw` — Pull a random card from the pool\n"
            f"> - {binder_icon}  `/binder` — Browse your card collection\n"
            f"> - {catalog_icon}  `/catalog` — Browse all available cards & expansions\n"
            f"> - {market_icon}  `/market` — Buy & sell cards with other players\n\n"
            "> -# Start by using `/draw` to pull your first card!"
        )

        super().__init__(
            description = description,
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )
        self.set_thumbnail(url=avatar_url)


class AccountRestoredEmbed(Embed):
    """
    Confirmation shown after an account is successfully restored.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        username:   str,
        avatar_url: str,
    ) -> None:
        self._icons      = icons
        self._username   = username
        self._avatar_url = avatar_url

        super().__init__(
            description = self._build_description(),
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )
        self.set_thumbnail(url=avatar_url)

    def _build_description(self) -> str:
        return (
            "**```Account Restored```**\n"
            "> Your account has been restored — everything is "
            "right where you left it.\n\n"
            f"{self._build_next_steps()}\n\n"
            "> -# Glad to have you back!"
        )

    def _build_next_steps(self) -> str:
        binder_icon = self._icons.get_ui("book_image")
        draw_icon   = self._icons.get_ui("image_plus")

        return (
            f"> - {binder_icon}  `/binder` — Check on your collection\n"
            f"> - {draw_icon}  `/draw` — Pick up where you left off"
        )


class AccountDeletedEmbed(Embed):
    """
    Confirmation shown after an account is successfully deleted.

    Shows a restore deadline for a normal (restorable) deletion, or a
    permanent-erasure notice when purge_mode is active.
    """

    def __init__(
        self,
        icons:          IconRegistry,
        username:       str,
        avatar_url:     str,
        permanent:      bool = False,
        retention_days: int  = 7,
    ) -> None:
        self._icons          = icons
        self._username       = username
        self._avatar_url     = avatar_url
        self._permanent      = permanent
        self._retention_days = retention_days

        super().__init__(
            description = self._build_description(),
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )
        self.set_thumbnail(url=avatar_url)

    def _build_description(self) -> str:
        delete_icon = self._icons.get_ui("delete")

        if self._permanent:
            return (
                "**```Account Deleted```**\n"
                f"> {delete_icon}  Your account has been **permanently "
                "deleted**. Your cards, balances, and progress are gone "
                "and cannot be recovered.\n\n"
                "> -# This action cannot be undone."
            )

        restore_icon = self._icons.get_ui("rotate_ccw")
        clock_icon   = self._icons.get_ui("clock_alert")
        deadline     = utils.format_dt(
            utils.utcnow() + timedelta(days=self._retention_days),
            style="R",
        )

        return (
            "**```Account Deleted```**\n"
            f"> {delete_icon}  Your account has been deleted. Your cards, "
            "balances, and progress are no longer accessible.\n\n"
            f"> - {restore_icon}  Changed your mind? Use `/restore` to get "
            "everything back.\n"
            f"> - {clock_icon}  If your account isn't restored, all data "
            f"will be permanently erased {deadline}.\n\n"
            "> -# We're sorry to see you go."
        )


class AccountBannedEmbed(Embed):
    """
    Displayed when a player attempts to interact with the bot while
    their account is banned.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        username:   str,
        avatar_url: str,
        reason:     str | None = None,
    ) -> None:
        self._icons      = icons
        self._username   = username
        self._avatar_url = avatar_url

        ban_icon    = icons.get_ui("shield_ban")
        reason_icon = icons.get_ui("message_square_warning")
        mail_icon   = icons.get_ui("mail")

        description = (
            "**```Account Banned```**\n"
            "> Your account has been banned and you can no longer "
            "interact with the card collecting community.\n\n"
        )

        if reason:
            description += (
                f"**```Reason```**\n"
                f"> {reason_icon}  {reason}\n\n"
            )

        description += (
            f"**```Need help?```**\n"
            f"> {mail_icon}  If you believe this was a mistake, "
            "please contact server staff.\n\n"
            f"> -# {ban_icon}  This action was taken by a moderator."
        )

        super().__init__(
            description = description,
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )
        self.set_thumbnail(url=avatar_url)


class NotRegisteredEmbed(Embed):
    """
    Displayed when a player attempts an action without a registered account.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        username: str,
        is_self:  bool = True,
    ) -> None:
        self._icons    = icons
        self._username = username
        self._is_self  = is_self


        super().__init__(
            description = self._build_description(),
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        alert_icon = self._icons.get_ui("triangle_alert")
        info_icon  = self._icons.get_ui("info")

        if self._is_self:
            alert_text = "**Stop!** You don't have an account yet"
        else:
            alert_text = f"**{self._username}** doesn't have an account yet."

        return (
            "**```Registration Error```**\n"
            f"> - {alert_icon} {alert_text}\n"
            f"> -# {info_icon} Use `/start` to create one."
        )


class RestoreRequiredEmbed(Embed):
    """
    Shown when a deleted account is eligible for restore.
    """
    def __init__(
        self,
        icons:      IconRegistry,
        username:   str,
        avatar_url: str,
    ) -> None:
        self._icons      = icons
        self._username   = username
        self._avatar_url = avatar_url

        super().__init__(
            description = self._build_description(),
            color       = Color.red(),
            timestamp   = utils.utcnow()
        )
        self.set_thumbnail(url=avatar_url)

    def _build_description(self) -> str:
        user_icon = self._icons.get_ui("user_lock")
        info_icon = self._icons.get_ui("info")

        return (
            "**```Restore Required```**\n"
            f"> - {user_icon} **Oops!** {self._username}, your account is "
            "deleted.\n"
            f"> -# {info_icon} Use `/restore` to pick up right where you "
            "left off."
        )




class AlreadyRegisteredEmbed(Embed):
    """
    Displayed when a player who already exists tries to use /start.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        username: str,
        is_self:  bool = True,
    ) -> None:
        self._icons    = icons
        self._username = username
        self._is_self  = is_self


        super().__init__(
            description = self._build_description(),
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        alert_icon  = self._icons.get_ui("triangle_alert")
        info_icon   = self._icons.get_ui("info")

        if self._is_self:
            alert_text = f"**Oops!** You've already created an account."
        else:
            alert_text = f"**Stop!** {self._username} already has an account."

        return (
            "**```Registration Error```**\n"
            f"> {alert_icon} {alert_text}\n"
            f"> -# {info_icon} *Use `/profile` to view your account.*"
        )



class StatusMismatchEmbed(Embed):
    """
    Generic fallback shown when an AccountStatusError doesn't have a
    specific embed — still communicates that it's a status problem,
    using the error's `.status` for minimal context.
    """
    def __init__(
        self,
        icons:      IconRegistry,
        status:     AccountStatus,
    ) -> None:
        self._icons      = icons
        self._status     = status

        super().__init__(
            description = self._build_description(),
            color       = Color.orange(),
            timestamp   = utils.utcnow()
        )

    def _build_description(self) -> str:
        icon   = self._icons.get_ui("triangle_alert")  # "alert" was never a defined icon
        status = self._status.label
        return f"""
        **```Status Mismatch```**
        > - {icon}  **Sorry!** Your account status (`{status}`) doesn't allow this right now.
        """

