from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from api.accounts import AccountService, status_cache
from api.economy import TransactionService
from api.leveling import calculate_level
from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    LevelRepository,
    PityRepository,
    CopyRepository,
    BanRepository,
)
from lib.enums import PaymentType

from .results import ActionResult
from .records import PlayerRecord

if TYPE_CHECKING:
    from lib.types import PlayerID
    from lib.enums import Currency
    from database import AsyncSession


__all__ = (
    "ModerationService",
)


LOG = logging.getLogger(__name__)


class ModerationService:
    """
    Looks a player up and acts on them, on an admin's behalf.

    Every mutating method takes the acting admin as `by` and logs the
    change at WARNING against that ID. There is no audit table; the log
    is the only record. Nothing here commits — the caller's transaction
    does.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._accounts = AccountService(session, cache=status_cache())

        self._players  = PlayerRepository(session)
        self._bans     = BanRepository(session)
        self._balances = BalanceRepository(session)
        self._levels   = LevelRepository(session)
        self._pity     = PityRepository(session)
        self._copies   = CopyRepository(session)
        self._history  = DrawHistoryRepository(session)

        self._transactions = TransactionService(session)

    # ── Inspection ────────────────────────────────────────────────────────────

    async def lookup(self, player_id: PlayerID, /) -> PlayerRecord:
        """
        Gather everything known about one Discord ID.

        Returns
        -------
        `PlayerRecord`
            Never `None`: an unregistered ID resolves to a record with
            status NONE and zero values.
        """
        status = await self._accounts.get_status(player_id)
        player = await self._player_row(player_id)
        ban    = await self._bans.get_ban(player_id)
        level  = await self._levels.get_level(player_id)
        last   = await self._history.get_last_draw(player_id)

        return PlayerRecord(
            player_id     = int(player_id),
            status        = status,
            registered_at = player.created_at if player else None,
            deleted_at    = player.deleted_at if player else None,
            ban_reason    = ban.reason if ban else None,
            banned_by     = ban.banned_by if ban else None,
            banned_at     = ban.created_at if ban else None,
            balances      = await self._balances.get_balances(player_id),
            xp            = level.total_xp if level else 0,
            level         = calculate_level(level.total_xp) if level else 0,
            pity          = await self._pity.get_pity(player_id),
            copies        = await self._copies.count_by_player(player_id),
            draws         = await self._history.count_by_player(player_id),
            last_draw_at  = last.drawn_at if last else None,
        )

    # ── Account Lifecycle ─────────────────────────────────────────────────────

    async def delete(
        self,
        player_id: PlayerID,
        /, *,
        by:        PlayerID,
    ) -> ActionResult:
        """Soft-delete an account, whatever its status."""
        player = await self._accounts.force_delete(player_id)

        if player is None:
            return ActionResult(False, "No account exists for that ID.")

        self._audit(by, "soft-deleted", player_id)
        return ActionResult(
            True,
            "Account soft-deleted.",
            "Restorable until the retention sweep purges it.",
        )

    async def restore(
        self,
        player_id: PlayerID,
        /, *,
        by:        PlayerID,
    ) -> ActionResult:
        """Restore a soft-deleted account."""
        player = await self._accounts.force_restore(player_id)

        if player is None:
            return ActionResult(False, "No account exists for that ID.")

        self._audit(by, "restored", player_id)
        return ActionResult(True, "Account restored.")

    async def purge(
        self,
        player_id: PlayerID,
        /, *,
        by:        PlayerID,
    ) -> ActionResult:
        """
        Permanently delete an account and everything it owns.

        Copies, balances, level and pity go; draw history and any ban
        survive.
        """
        purged = await self._accounts.force_purge(player_id)

        if not purged:
            return ActionResult(False, "No account exists for that ID.")

        self._audit(by, "PURGED", player_id, level=logging.ERROR)
        return ActionResult(
            True,
            "Account permanently purged.",
            "Copies, balances, level and pity are gone. Draw history and "
            "any ban survive.",
        )

    # ── Bans ──────────────────────────────────────────────────────────────────

    async def ban(
        self,
        player_id: PlayerID,
        /, *,
        reason:    str,
        by:        PlayerID,
    ) -> ActionResult:
        """
        Ban a Discord ID, or revise an existing ban's reason.

        The ID need not be registered — a ban is recorded against the
        Discord ID itself, so a purge cannot launder one.
        """
        await self._accounts.ban(player_id, reason=reason, banned_by=by)

        self._audit(by, f"banned ({reason})", player_id)
        return ActionResult(True, "Player banned.", f"Reason: {reason}")

    async def unban(
        self,
        player_id: PlayerID,
        /, *,
        by:        PlayerID,
    ) -> ActionResult:
        """Lift a ban."""
        lifted = await self._accounts.unban(player_id)

        if not lifted:
            return ActionResult(False, "That ID was not banned.")

        self._audit(by, "unbanned", player_id)
        return ActionResult(True, "Ban lifted.")

    # ── Economy and Progress ──────────────────────────────────────────────────

    async def adjust_balance(
        self,
        player_id: PlayerID,
        /, *,
        currency:  Currency,
        amount:    int,
        by:        PlayerID,
    ) -> ActionResult:
        """
        Credit or debit a balance by a signed amount.

        A debit past zero clamps to zero. Refused for a zero amount, and
        for an ID with no player row.

        Parameters
        ----------
        amount : `int`
            Signed: positive credits, negative debits.
        """
        if not await self._registered(player_id):
            return ActionResult(False, "No account exists for that ID.")

        if amount == 0:
            return ActionResult(False, "Nothing to adjust — amount was zero.")

        before = await self._balances.get_balance(player_id, currency)
        after  = max(before + amount, 0)
        await self._balances.set_balance(player_id, currency, after)

        # The logged movement is the delta that landed, not the delta
        # asked for. A debit past zero is clamped above, and recording
        # the request would leave the log unable to reproduce the
        # balance it claims to describe.
        # Written on this transaction rather than buffered. An
        # adjustment is one admin action, so there is nothing to
        # amortise, and it is the movement most likely to be audited.
        # The direction is the method rather than the sign: a credit
        # reaches the player from the system, a debit leaves them for
        # it.
        moved = after - before
        if moved > 0:
            await self._transactions.system_to_player(
                player_id,
                type            = PaymentType.ADMIN_ADJUSTMENT,
                currency        = currency,
                amount          = moved,
                balance         = after,
                counterparty_id = by,
                durable         = True,
            )
        elif moved < 0:
            await self._transactions.player_to_system(
                player_id,
                type            = PaymentType.ADMIN_ADJUSTMENT,
                currency        = currency,
                amount          = -moved,
                balance         = after,
                counterparty_id = by,
                durable         = True,
            )

        self._audit(
            by,
            f"adjusted {currency.value} by {amount:+,} ({before:,} to {after:,})",
            player_id,
        )
        detail = (
            f"Clamped at zero — {before + amount:+,} would have gone negative."
            if before + amount < 0 else None
        )
        return ActionResult(
            True,
            f"{currency.value.title()}: `{before:,}` to `{after:,}`.",
            detail,
        )

    async def set_xp(
        self,
        player_id: PlayerID,
        /, *,
        amount:    int,
        by:        PlayerID,
    ) -> ActionResult:
        """
        Set a player's total XP, and with it their level.

        Refused for a negative amount, and for an ID with no player row.
        """
        if not await self._registered(player_id):
            return ActionResult(False, "No account exists for that ID.")

        if amount < 0:
            return ActionResult(False, "XP cannot be negative.")

        await self._levels.set_xp(player_id, amount)

        self._audit(by, f"set XP to {amount:,}", player_id)
        return ActionResult(
            True,
            f"XP set to `{amount:,}`.",
            f"Level is now `{calculate_level(amount)}`.",
        )

    async def reset_pity(
        self,
        player_id: PlayerID,
        /, *,
        by:        PlayerID,
    ) -> ActionResult:
        """Reset a player's pity streak to zero."""
        before = await self._pity.get_pity(player_id)
        await self._pity.reset_pity(player_id)

        self._audit(by, f"reset pity (was {before})", player_id)
        return ActionResult(True, f"Pity reset from `{before}` to `0`.")

    # ── Internals ─────────────────────────────────────────────────────────────

    async def _player_row(self, player_id: PlayerID):
        """
        Fetch a player row whether or not it is soft-deleted.

        `get` applies the repository's visibility scope and so cannot see
        a deleted account.
        """
        return (
            await self._players.get(player_id)
            or await self._players.get_deleted(player_id)
        )

    async def _registered(self, player_id: PlayerID) -> bool:
        """
        Whether a player row exists, deleted or not.

        Asked of the repository rather than of the resolved status: a
        banned ID reads as BANNED whether or not it has a row.
        """
        return await self._player_row(player_id) is not None

    def _audit(
        self,
        by:        PlayerID,
        what:      str,
        player_id: PlayerID,
        *,
        level:     int = logging.WARNING,
    ) -> None:
        """Record that an admin changed something about a player."""
        LOG.log(level, "Admin %s %s player %s.", by, what, player_id)
