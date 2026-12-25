"""
Error Resolution
~~~~~~~~~~~~~~~~
The one place an exception becomes the embed that explains it.

Every cog used to import this from `bot/cogs/accounts/`, which made the
accounts extension a dependency of eight others for no reason beyond
where the function happened to live. It lives here instead, beside the
embeds it returns, and no cog imports another cog to answer an error.

One flat `match` over every family. `match` already walks the class
hierarchy, so a second dispatch level would only read the error twice.
A family earns its own function when its cases are long or when it
needs an argument the others do not, which is true of payments and of
nothing else yet.

Returning None is an answer, and a load-bearing one: the error is not a
refusal this bot words, and the caller decides between staying silent
because a gate has already replied, and showing a generic failure.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import app_commands, utils

from ..errors import (
    DrawFeatureDisabled,
    ChallengeFailed,
    NotAdminError,
    TimezoneRefused,
)

from api.accounts import (
    RegistrationClosedError,
    RestorationClosedError,
    AlreadyRegisteredError,
    RestoreRequiredError,
    DeletionClosedError,
    AccountStatusError,
    AccountBannedError,
    NotRegisteredError,
)
from api.payments import (
    RecipientDeclinesPaymentsError,
    CurrencyNotTransferableError,
    RecipientUnavailableError,
    SenderLevelTooLowError,
    InsufficientFundsError,
    AmountNotANumberError,
    AmountOutOfRangeError,
    PaymentThrottledError,
    SelfPaymentError,
    PaymentError,
)
from api.content import ContentNotFoundError
from api.grading import (
    SubmissionNotFoundError,
    CopyAlreadyGradedError,
    CopyNotAvailableError,
    CopyNotFoundError,
    CannotAffordError,
    NoFreeSlotError,
    NotFinishedError,
    GradingError,
)
from api.draw import (
    DrawPoolUnavailable,
    DrawError,
)

from .accounts import (
    AlreadyRegisteredEmbed,
    RestoreRequiredEmbed,
    StatusMismatchEmbed,
    AccountBannedEmbed,
    NotRegisteredEmbed,
)
from .errors import (
    RegistrationClosedEmbed,
    RestorationClosedEmbed,
    PoolUnavailableEmbed,
    ChallengeFailedEmbed,
    DeletionClosedEmbed,
    AccessDeniedEmbed,
    RateLimitedEmbed,
    TimezoneRefusedEmbed,
)
from .features import FeatureDisabledEmbed
from .payments import PaymentRefusedEmbed
from .grading  import GradingRefusedEmbed
from .catalog  import CatalogNotFoundEmbed

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry

    type User = discord.User | discord.Member


__all__ = (
    "resolve_error_embed",
)


LOG = logging.getLogger(__name__)


# ── Resolver ──────────────────────────────────────────────────────────────────

def resolve_error_embed(
    error: Exception,
    icons: IconRegistry,
    user:  User,
    *,
    recipient: User | None = None,
) -> discord.Embed | None:
    """
    Map a raised error to the embed that explains it to the player.

    Parameters
    ----------
    error : `Exception`
        The error raised by a check or a command body, already unwrapped
        from any `CommandInvokeError`.
    icons : `IconRegistry`
        The bot's icon registry, for embeds that render icons.
    user : `User`
        The invoking player, for embeds that name or picture them. Every
        account refusal is worded about the invoker, including the ones
        a payment raises: the service checks the sender's status and
        never the recipient's.
    recipient : `User` | `None`
        The player a transfer was aimed at, named by the payment
        refusals that are about them. Required only for those.

    Returns
    -------
    `discord.Embed` | `None`
        The embed to show, or None if this error is not one the bot
        words a refusal for.
    """
    match error:
        # The two families with their own function, first: both roots
        # sit above cases below, and a family function returning None
        # propagates as this one's None.
        case PaymentError():
            return _resolve_payment(error, icons, recipient or user)
        case DrawError() | DrawFeatureDisabled() | ChallengeFailed():
            return _resolve_draw(error, icons, user)
        case GradingError():
            return _resolve_grading(error, icons)

        case NotRegisteredError():
            return NotRegisteredEmbed(
                icons    = icons,
                username = user.name,
            )
        case AlreadyRegisteredError():
            return AlreadyRegisteredEmbed(
                icons    = icons,
                username = user.name,
            )
        case RestoreRequiredError():
            return RestoreRequiredEmbed(
                icons      = icons,
                username   = user.name,
                avatar_url = user.display_avatar.url,
            )
        case AccountBannedError():
            # `reason` is None wherever the raiser only asked *whether*
            # the ID is banned, as a check predicate does. The embed
            # drops its reason block rather than printing "None".
            return AccountBannedEmbed(
                icons      = icons,
                username   = user.name,
                avatar_url = user.display_avatar.url,
                reason     = error.reason,
            )
        case RegistrationClosedError():
            return RegistrationClosedEmbed(icons=icons)
        case DeletionClosedError():
            return DeletionClosedEmbed(icons=icons)
        case RestorationClosedError():
            return RestorationClosedEmbed(icons=icons)
        case AccountStatusError():
            # Every concrete status error has its own case above, so
            # this catches a status added before its embed exists. It
            # still says more than a generic internal error would: it
            # is a status problem, and `.status` says which.
            return StatusMismatchEmbed(
                icons  = icons,
                status = error.status,
            )

        case ContentNotFoundError():
            return CatalogNotFoundEmbed(
                icons       = icons,
                entity_type = error.label,
                entity_id   = error.entity_id,
                in_database = error.in_database,
            )

        case NotAdminError():
            LOG.warning(
                "Non-admin %s (%s) attempted an admin command.",
                user.name,
                user.id,
            )
            return AccessDeniedEmbed(icons)

        case app_commands.CommandOnCooldown():
            # Raised by a check and never by a command body, so it
            # carries no feature-specific meaning. Every cog answered
            # it separately before; it is answered once here.
            return RateLimitedEmbed(icons, error.retry_after)

        case TimezoneRefused():
            # Raised by the timezone modal when both inputs are filled,
            # or when the text input contains an invalid IANA key.
            return TimezoneRefusedEmbed(icons)

        case _:
            return None


# ── Draw ──────────────────────────────────────────────────────────────────────

def _resolve_draw(
    error: Exception,
    icons: IconRegistry,
    user:  User,
) -> discord.Embed | None:
    """
    Map a refused draw to the embed that explains it.

    Returns None for the `DrawError` subclasses that have no player
    facing wording, a pool inconsistency and a copy that cannot be
    discarded, so they are logged and answered generically rather than
    given a confident sentence the player cannot act on.
    """
    match error:
        case DrawFeatureDisabled():
            return FeatureDisabledEmbed(icons, "Draws")
        case DrawPoolUnavailable():
            LOG.error(
                "Refused a draw for %s (%s) — pool %r has nothing "
                "drawable.",
                user.name,
                user.id,
                error.pool_id,
            )
            return PoolUnavailableEmbed(icons)
        case ChallengeFailed():
            # The view has already told the player, in place. Reaching
            # here means the error escaped that path, so answer rather
            # than leaving the interaction hanging.
            return ChallengeFailedEmbed(icons)
        case _:
            return None


# ── Grading ───────────────────────────────────────────────────────────────────

def _resolve_grading(
    error: Exception,
    icons: IconRegistry,
) -> discord.Embed | None:
    """
    Map a refused grading action to the embed that explains it.

    Its own function for the reason the payments one has: seven cases
    each build the same embed from a different three sentences, which
    is a block long enough to read on its own. It takes no user,
    because every one of these refusals is about a copy or a slot
    rather than about who asked.

    The wording lives here rather than on the errors, so an error stays
    loggable without a player-facing sentence attached to it and
    `GradingRefusedEmbed` stays one layout rather than seven.
    """
    match error:
        case NoFreeSlotError():
            return GradingRefusedEmbed(
                icons,
                title = "No Free Slots",
                line  = (
                    f"All `{error.capacity}` of your grading slots are"
                    " in use."
                ),
                hint  = (
                    "Claim a finished card, or cancel one, to free a"
                    " slot."
                ),
            )
        case CopyNotFoundError():
            return GradingRefusedEmbed(
                icons,
                title = "No Such Copy",
                line  = f"You hold no copy tagged `#{error.tag}`.",
                hint  = "A copy's tag is on its page in your binder.",
            )
        case CopyNotAvailableError():
            return GradingRefusedEmbed(
                icons,
                title = "Card Unavailable",
                line  = (
                    f"Copy `#{error.tag}` is already"
                    f" `{error.state.value}`."
                ),
                hint  = "Only a card free in your binder can be graded.",
            )
        case CopyAlreadyGradedError():
            grade = error.grade
            return GradingRefusedEmbed(
                icons,
                title = "Already Graded",
                line  = (
                    f"Copy `#{error.tag}` scored"
                    f" `{grade.label} ({grade.value:g})`."
                ),
                hint  = "A grade is permanent. A card is graded once.",
            )
        case CannotAffordError():
            currency = error.currency
            return GradingRefusedEmbed(
                icons,
                title = "Insufficient Funds",
                line  = (
                    f"Grading this card costs `{error.cost:,}`"
                    f" **{currency.label}**, which is"
                    f" `{error.shortfall:,}` more than you hold."
                ),
                hint  = "Draw cards and discard duplicates to earn more.",
            )
        case NotFinishedError():
            ready = utils.format_dt(error.finishes_at, "R")
            return GradingRefusedEmbed(
                icons,
                title = "Still Grading",
                line  = f"This card is ready {ready}.",
                hint  = "Press Refresh once the wait is over.",
            )
        case SubmissionNotFoundError():
            return GradingRefusedEmbed(
                icons,
                title = "Nothing To Do",
                line  = "That submission is no longer at the grader.",
                hint  = "Press Refresh to see where your slots stand.",
            )
        case _:
            return None


# ── Payments ──────────────────────────────────────────────────────────────────

def _resolve_payment(
    error:     Exception,
    icons:     IconRegistry,
    recipient: User,
) -> discord.Embed | None:
    """
    Map a refused transfer to the embed that explains it.

    Its own function because every case builds the same embed from a
    different three sentences, which is a block long enough to read on
    its own, and because it is the only family that words a refusal
    about somebody other than the invoker.

    The wording lives here rather than on the errors, so an error stays
    loggable without a player-facing sentence attached to it, and
    `PaymentRefusedEmbed` stays one layout rather than nine.
    """
    match error:
        case SelfPaymentError():
            return PaymentRefusedEmbed(
                icons,
                title = "Nice Try",
                line  = "You cannot pay yourself.",
            )
        case CurrencyNotTransferableError():
            allowed = ", ".join(
                f"**{currency.label}**" for currency in error.allowed
            )
            return PaymentRefusedEmbed(
                icons,
                title = "Not Transferable",
                line  = (
                    f"**{error.currency.label}** cannot be sent to"
                    " another player."
                ),
                hint  = f"You can send: {allowed}.",
            )
        case AmountNotANumberError():
            return PaymentRefusedEmbed(
                icons,
                title = "Not A Number",
                line  = f"`{error.typed}` is not an amount.",
                hint  = "Enter digits only, such as `2500`.",
            )
        case AmountOutOfRangeError():
            bound = "small" if error.is_under else "large"
            return PaymentRefusedEmbed(
                icons,
                title = "Amount Out Of Range",
                line  = f"`{error.amount:,}` is too {bound} to send.",
                hint  = (
                    f"One payment moves between `{error.minimum:,}`"
                    f" and `{error.maximum:,}`."
                ),
            )
        case PaymentThrottledError():
            seconds = round(error.retry_after)
            target  = (
                f"**{recipient.display_name}** again"
                if error.per_player else "anyone"
            )
            return PaymentRefusedEmbed(
                icons,
                title = "Slow Down",
                line  = f"You can pay {target} in `{seconds}s`.",
                hint  = (
                    "Payments are rate limited to keep the economy"
                    " honest."
                ),
            )
        case RecipientUnavailableError():
            return PaymentRefusedEmbed(
                icons,
                title = "Cannot Be Paid",
                line  = (
                    f"**{recipient.display_name}** has no active"
                    " account."
                ),
                hint  = "They need to register before they can be paid.",
            )
        case RecipientDeclinesPaymentsError():
            return PaymentRefusedEmbed(
                icons,
                title = "Not Accepting Payments",
                line  = (
                    f"**{recipient.display_name}** has payments"
                    " turned off."
                ),
                hint  = "They can turn them back on in `/settings`.",
            )
        case SenderLevelTooLowError():
            return PaymentRefusedEmbed(
                icons,
                title = "Level Too Low",
                line  = (
                    "Paying another player needs level"
                    f" `{error.required}`."
                ),
                hint  = (
                    f"You are on level `{error.level}`. Draw cards to"
                    " earn XP."
                ),
            )
        case InsufficientFundsError():
            currency = error.currency
            return PaymentRefusedEmbed(
                icons,
                title = "Insufficient Funds",
                line  = (
                    f"Sending `{error.amount:,}` **{currency.label}**"
                    f" needs `{error.shortfall:,}` more than you hold."
                ),
                hint  = f"You have `{error.held:,}`.",
            )
        case _:
            return None
