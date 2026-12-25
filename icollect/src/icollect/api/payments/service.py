from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
import logging

from database.repositories import (
    PaymentHistoryRepository,
    SettingRepository,
    BalanceRepository,
    LevelRepository,
)
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)
from api.economy import TransactionService
from api.leveling import calculate_level
from lib.enums import (
    PaymentType,
    Setting,
)

from .errors import (
    RecipientDeclinesPaymentsError,
    CurrencyNotTransferableError,
    RecipientUnavailableError,
    SenderLevelTooLowError,
    InsufficientFundsError,
    AmountOutOfRangeError,
    PaymentThrottledError,
    SelfPaymentError,
)
from .types import TransferResult

if TYPE_CHECKING:
    from typing import Sequence
    from database.models import PaymentHistory
    from database.types import AsyncSession
    from lib.types import PlayerID
    from lib.enums import Currency
    from .throttle import PaymentThrottle


__all__ = (
    "PLAYER_REASONS",
    "PaymentsService",
)


LOG = logging.getLogger(__name__)


PLAYER_REASONS = frozenset({
    PaymentType.TRANSFER,
    PaymentType.PURCHASE,
})
"""The payment types a player initiated, as `/transactions` reports."""


class PaymentsService:
    """
    Moves currency from one player to another, and reads back what
    moved.

    `transfer` raises every refusal rather than returning one: a
    transfer either happened in full or did not happen. Both balance
    writes go on the caller's transaction, so they commit together or
    not at all, and the two log rows are staged through
    `TransactionService` until that same commit.

    A refusal never starts a spam window; `PaymentThrottle.record`
    runs only after the writes.
    """

    HISTORY_LIMIT: ClassVar[int] = 100
    """Most rows `load_history` reads in one query."""

    def __init__(
        self,
        session:      AsyncSession,
        *,
        transferable: Sequence[Currency],
        min_amount:   int,
        max_amount:   int,
        min_level:    int,
        throttle:     PaymentThrottle,
    ) -> None:
        self._transferable = tuple(transferable)
        self._min_amount   = min_amount
        self._max_amount   = max_amount
        self._min_level    = min_level
        self._throttle     = throttle

        self._accounts     = AccountService(session, cache=status_cache())
        self._balances     = BalanceRepository(session)
        self._levels       = LevelRepository(session)
        self._settings     = SettingRepository(session)
        self._history      = PaymentHistoryRepository(session)
        self._transactions = TransactionService(session)

    # ── Transfers ─────────────────────────────────────────────────────────────

    async def transfer(
        self,
        sender_id:    PlayerID,
        recipient_id: PlayerID,
        *,
        currency:     Currency,
        amount:       int,
    ) -> TransferResult:
        """
        Move currency from one player to another.

        The debit carries the funds comparison in its own `WHERE`, so
        no balance is read beforehand and a concurrent spend cannot
        slip between the check and the write.

        Parameters
        ----------
        currency : `Currency`
            The currency to move. Must be on the config's transferable
            list.
        amount : `int`
            How much to move, as a positive magnitude within the
            config's bounds.

        Returns
        -------
        `TransferResult`
            What moved, and both balances after it.

        Raises
        ------
        `SelfPaymentError`
            If the two IDs are the same.
        `CurrencyNotTransferableError`
            If the currency is not on the transferable list.
        `AmountOutOfRangeError`
            If the amount is outside the configured bounds.
        `PaymentThrottledError`
            If the sender has not cleared either spam window.
        `RecipientUnavailableError`
            If the recipient has no active account.
        `RecipientDeclinesPaymentsError`
            If the recipient has `ACCEPT_PAYMENTS` off.
        `SenderLevelTooLowError`
            If the sender has not reached `min_level`.
        `InsufficientFundsError`
            If the sender cannot cover the amount.
        `AccountStatusError`
            If the sender's own account stopped being active between
            the command's check and this call.
        """
        if int(sender_id) == int(recipient_id):
            raise SelfPaymentError()

        if currency not in self._transferable:
            raise CurrencyNotTransferableError(currency, self._transferable)

        if not self._min_amount <= amount <= self._max_amount:
            raise AmountOutOfRangeError(
                amount,
                self._min_amount,
                self._max_amount,
            )

        self._require_clear_windows(sender_id, recipient_id)

        await self._require_sender(sender_id)
        await self._require_recipient(recipient_id)
        await self._require_sender_level(sender_id)

        sender_balance = await self._balances.deduct_balance(
            sender_id, currency, amount,
        )

        if sender_balance is None:
            held = await self._balances.get_balance(sender_id, currency)
            raise InsufficientFundsError(currency, amount, held)

        recipient_balance = await self._balances.add_balance(
            recipient_id, currency, amount,
        )

        await self._transactions.player_to_player(
            sender_id,
            recipient_id,
            type              = PaymentType.TRANSFER,
            currency          = currency,
            amount            = amount,
            sender_balance    = sender_balance,
            recipient_balance = recipient_balance,
        )
        self._throttle.record(sender_id, recipient_id)

        LOG.info(
            "Player %s paid player %s %d %s.",
            sender_id,
            recipient_id,
            amount,
            currency.value,
        )
        return TransferResult(
            currency          = currency,
            amount            = amount,
            sender_balance    = sender_balance,
            recipient_balance = recipient_balance,
        )

    # ── History ───────────────────────────────────────────────────────────────

    async def load_history(
        self,
        player_id: PlayerID,
        /,
    ) -> list[PaymentHistory]:
        """
        Read one player's own transactions, newest first.

        Scoped to `PLAYER_REASONS`, so what comes back is what the
        player did with somebody rather than what the game paid them.
        Both directions arrive in one list, each row carrying this
        player's side in the sign of `amount`.

        Returns
        -------
        `list[PaymentHistory]`
            Their newest transactions, capped at `HISTORY_LIMIT`, or
            an empty list for a player who has never made one.
        """
        return await self._history.get_history(
            player_id = player_id,
            type      = PLAYER_REASONS,
            limit     = self.HISTORY_LIMIT,
        )

    # ── Receipts ──────────────────────────────────────────────────────────────

    async def wants_receipt(self, player_id: PlayerID, /) -> bool:
        """
        Whether this player wants a DM when another player pays them.

        Reads `Setting.PAYMENT_RECEIPTS`. Its own call rather than a
        field on `TransferResult`, so a refused transfer never pays
        for the query.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have never
            made one.
        """
        return await self._settings.is_enabled(
            player_id, Setting.PAYMENT_RECEIPTS,
        )

    # ── Guards ────────────────────────────────────────────────────────────────

    def _require_clear_windows(
        self,
        sender_id:    PlayerID,
        recipient_id: PlayerID,
    ) -> None:
        """
        Refuse a sender who has not cleared a spam window yet.

        Raises
        ------
        `PaymentThrottledError`
            If either window is still open, carrying the one that is.
        """
        throttled = self._throttle.check(sender_id, recipient_id)

        if throttled is not None:
            raise PaymentThrottledError(
                throttled.retry_after,
                throttled.per_player,
            )

    async def _require_sender(self, sender_id: PlayerID, /) -> None:
        """
        Refuse a sender whose own account is no longer active.

        Raises
        ------
        `AccountStatusError`
            If their account is anything but ACTIVE. The concrete
            subclass names which status it found.
        """
        await self._accounts.require_status(
            sender_id,
            AccountStatus.ACTIVE,
        )

    async def _require_sender_level(self, sender_id: PlayerID, /) -> None:
        """
        Refuse a sender who has not levelled into payments yet.

        Resolves XP through `calculate_level` rather than through
        `LevelingService`, which would also reconcile the sender's
        unlock rows.

        Raises
        ------
        `SenderLevelTooLowError`
            If their level is below `min_level`, carrying both
            figures.
        """
        required = self._min_level
        total    = await self._levels.get_xp(sender_id)
        level    = calculate_level(total)

        if level < required:
            raise SenderLevelTooLowError(level, required)

    async def _require_recipient(self, recipient_id: PlayerID, /) -> None:
        """
        Refuse a recipient who cannot or will not receive currency.

        Both refusals are worded about the other player, unlike the
        sender's own. The status is read first, so a player who cannot
        be paid at all is never reported as having declined.

        Raises
        ------
        `RecipientUnavailableError`
            If their account is anything but ACTIVE.
        `RecipientDeclinesPaymentsError`
            If their account is active and they have
            `ACCEPT_PAYMENTS` off.
        """
        status = await self._accounts.get_status(recipient_id)

        if status is not AccountStatus.ACTIVE:
            raise RecipientUnavailableError(int(recipient_id), status)

        accepts = await self._settings.is_enabled(
            recipient_id, Setting.ACCEPT_PAYMENTS,
        )

        if not accepts:
            raise RecipientDeclinesPaymentsError(int(recipient_id))
