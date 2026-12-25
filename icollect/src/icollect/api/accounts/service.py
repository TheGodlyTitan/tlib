from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    timedelta,
    datetime,
    UTC,
)
import logging

from database.repositories import (
    BalanceRepository,
    PlayerRepository,
    BanRepository,
)
from api.economy import TransactionService
from lib.enums import PaymentType

from .errors import (
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountBannedError,
    NotRegisteredError,
)
from .status import AccountStatus
from .cache import StatusCache

if TYPE_CHECKING:
    from database.models import (
        BannedPlayer,
        Player,
    )
    from database.types import AsyncSession
    from lib.types import (
        CurrencyAmounts,
        PlayerID,
    )


__all__ = (
    "AccountService",
)


LOG = logging.getLogger(__name__)


class AccountService:
    """
    Owns the account lifecycle: what state an account is in, and every
    transition between those states.

    `get_status` is the one question the rest of the bot asks about an
    account, and every guard here is a check on its answer rather than a
    lookup of its own. Bans resolve here for the same reason: a ban
    changes what `get_status` returns, so it has to invalidate the cache
    every other transition does.

    Every method flushes and none commit. `iCollectAPI.get_service`
    commits on a clean exit and rolls back on any exception, so a
    transition that raises part-way leaves nothing behind.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        cache:   StatusCache | None = None,
    ) -> None:
        self._players  = PlayerRepository(session)
        self._balances = BalanceRepository(session)
        self._bans     = BanRepository(session)

        self._transactions = TransactionService(session)
        # A caller that passes no cache gets a private one, which is a
        # cache of no use to anyone — every service instance is built per
        # request. That is the right default for a test; the cogs pass the
        # extension's shared cache.
        self._cache = cache if cache is not None else StatusCache(enabled=False)

    # ── Status ────────────────────────────────────────────────────────────────

    async def get_status(self, player_id: PlayerID, /) -> AccountStatus:
        """
        Resolve a Discord ID's account state.

        Answers from the status cache where it can, and populates it on a
        miss.

        Returns
        -------
        `AccountStatus`
            BANNED if the ID is banned, whatever its player row says and
            even with no player row at all. Otherwise ACTIVE if
            registered and not deleted, DELETED if soft-deleted, NONE if
            never registered.
        """
        cached = self._cache.get(player_id)
        if cached is not None:
            return cached

        status = await self._resolve_status(player_id)
        self._cache.set(player_id, status)
        return status

    async def _resolve_status(self, player_id: PlayerID) -> AccountStatus:
        """Read a Discord ID's account state from the database."""
        if await self._bans.is_banned(player_id):
            return AccountStatus.BANNED

        if await self._players.exists(player_id):
            return AccountStatus.ACTIVE

        if await self._players.get_deleted(player_id) is not None:
            return AccountStatus.DELETED

        return AccountStatus.NONE

    async def is_registered(self, player_id: PlayerID, /) -> bool:
        """
        Return whether an ID may take game actions.

        True only for ACTIVE, so a banned player with an otherwise good
        account reads as False.
        """
        return await self.get_status(player_id) is AccountStatus.ACTIVE

    # ── Registration ──────────────────────────────────────────────────────────

    async def register(
        self,
        player_id:         PlayerID,
        starting_balances: CurrencyAmounts | None = None,
    ) -> Player:
        """
        Register a brand-new account and grant its starting balances.

        The player row and its starting balances are written on one
        transaction, so an account never exists without the balances it
        was promised.

        Parameters
        ----------
        starting_balances : `CurrencyAmounts` | `None`
            Currency amounts to grant. Only the currencies listed get a
            balance row — the rest are created on first use and read as
            zero until then.

        Returns
        -------
        `Player`
            The newly created player.

        Raises
        ------
        `AccountBannedError`
            If the ID is banned.
        `AlreadyRegisteredError`
            If the ID already has an ACTIVE account.
        `RestoreRequiredError`
            If the ID has a DELETED account; `restore` is the way back,
            not a second registration.
        """
        await self.require_status(player_id, AccountStatus.NONE)

        player = await self._players.register(player_id)

        if starting_balances:
            credited = await self._balances.add_balances(
                player_id, starting_balances,
            )
            # Written on this transaction rather than buffered. A
            # registration grant happens once in an account's life, so
            # there is nothing to amortise, and the row landing with
            # the balance it describes is worth more than the saved
            # write.
            for currency, balance in credited.items():
                await self._transactions.system_to_player(
                    player_id,
                    type      = PaymentType.REGISTRATION,
                    currency  = currency,
                    amount    = starting_balances[currency],
                    balance   = balance,
                    durable   = True,
                )

        self._cache.invalidate(player_id)
        LOG.info(
            "Player %s registered with starting balances: %s",
            player_id,
            starting_balances or {},
        )
        return player

    async def restore(self, player_id: PlayerID, /) -> Player:
        """
        Restore a soft-deleted account.

        The player finds their collection, balances and progress as they
        left them. An account stays restorable until the retention sweep
        physically removes it — past its advertised window included, if
        the sweep has not yet run.

        Returns
        -------
        `Player`
            The restored player.

        Raises
        ------
        `AccountBannedError`
            If the ID is banned.
        `NotRegisteredError`
            If the ID has never registered — there is nothing to restore.
        `AlreadyRegisteredError`
            If the account is already ACTIVE.
        """
        await self.require_status(player_id, AccountStatus.DELETED)

        player = await self._players.restore(player_id)

        self._cache.invalidate(player_id)
        LOG.info("Player %s restored their account.", player_id)
        return player

    async def unregister(self, player_id: PlayerID, /) -> Player:
        """
        Soft-delete an account, leaving everything it owns in place and
        the account restorable.

        Returns
        -------
        `Player`
            The now soft-deleted player.

        Raises
        ------
        `AccountBannedError`
            If the ID is banned.
        `NotRegisteredError`
            If there is no ACTIVE account to delete.
        `RestoreRequiredError`
            If the account is already soft-deleted.
        """
        await self.require_status(player_id, AccountStatus.ACTIVE)

        player = await self._players.soft_delete(player_id)

        self._cache.invalidate(player_id)
        LOG.info("Player %s deleted their account.", player_id)
        return player

    async def purge(self, player_id: PlayerID, /) -> None:
        """
        Permanently and irreversibly delete an account.

        Accepts an ACTIVE account as well as a DELETED one: the
        retention sweep purges accounts already deleted, and
        `deletion.purge_mode` purges an active one outright. The
        database cascades the player's copies, balances, level and pity;
        their draw history and any ban against them survive.

        Raises
        ------
        `NotRegisteredError`
            If no account exists for that ID, deleted or otherwise.
        """
        status = await self.get_status(player_id)

        if not await self._account_exists(player_id, status):
            raise NotRegisteredError(player_id)

        await self._players.delete(player_id)

        self._cache.invalidate(player_id)
        LOG.warning("Player %s permanently purged — irreversible.", player_id)

    # ── Guards ────────────────────────────────────────────────────────────────

    async def require_status(
        self,
        player_id: PlayerID,
        required:  AccountStatus,
    ) -> None:
        """
        Raise the error matching the ID's actual status unless it is the
        one required.

        A caller confirming a status mid-write comes through here rather
        than pairing `get_status` with a mapping of its own.

        Parameters
        ----------
        required : `AccountStatus`
            The status the caller needs.

        Raises
        ------
        `AccountStatusError`
            The subclass corresponding to the actual status.
        """
        status = await self.get_status(player_id)
        if status is required:
            return

        raise await self._status_error(player_id, status)

    async def _status_error(
        self,
        player_id: PlayerID,
        status:    AccountStatus,
    ) -> Exception:
        """
        Return the error that reports a given status.

        The BANNED case reads the ban row, so the error it returns can
        carry the reason.

        Parameters
        ----------
        status : `AccountStatus`
            The status that blocked the action.

        Returns
        -------
        `Exception`
            The matching `AccountStatusError` subclass, unraised.
        """
        match status:
            case AccountStatus.BANNED:
                ban = await self._bans.get_ban(player_id)
                return AccountBannedError(
                    player_id, ban.reason if ban is not None else None
                )
            case AccountStatus.ACTIVE:
                return AlreadyRegisteredError(player_id)
            case AccountStatus.DELETED:
                return RestoreRequiredError(player_id)
            case _:
                return NotRegisteredError(player_id)

    async def _account_exists(
        self,
        player_id: PlayerID,
        status:    AccountStatus,
    ) -> bool:
        """
        Return whether a player row exists for an ID, deleted or not.

        Parameters
        ----------
        status : `AccountStatus`
            The ID's already-resolved status. Answers this on its own
            for every case but BANNED, which says nothing either way
            and so costs two reads.
        """
        if status is not AccountStatus.BANNED:
            return status.is_registered

        return (
            await self._players.exists(player_id)
            or await self._players.get_deleted(player_id) is not None
        )

    # ── Retention ─────────────────────────────────────────────────────────────

    async def get_purge_eligible(
        self,
        retention_days: int,
        /, *,
        limit:          int | None = None,
    ) -> list[PlayerID]:
        """
        Return the IDs of deleted accounts past their retention window.

        Oldest deletion first, so a capped sweep takes the longest-expired
        accounts rather than an arbitrary subset.

        Parameters
        ----------
        retention_days : `int`
            Days after deletion before an account becomes purge-eligible.
        limit : `int` | `None`
            Maximum IDs to return. `None` means every eligible account.

        Returns
        -------
        `list[PlayerID]`
            Eligible IDs, or an empty list.
        """
        players = await self._players.get_deleted_before(
            self._retention_cutoff(retention_days), limit=limit
        )
        return [player.id for player in players]

    async def count_purge_eligible(self, retention_days: int, /) -> int:
        """
        Return how many deleted accounts are past their retention window.

        The uncapped total behind a capped sweep.

        Parameters
        ----------
        retention_days : `int`
            Days after deletion before an account becomes purge-eligible.
        """
        return await self._players.count_deleted_before(
            self._retention_cutoff(retention_days)
        )

    @staticmethod
    def _retention_cutoff(retention_days: int) -> datetime:
        """
        Return the timestamp a deletion must predate to be purge-eligible.

        Returns
        -------
        `datetime`
            Now, less the window, in UTC.
        """
        return datetime.now(UTC) - timedelta(days=retention_days)

    # ── Moderation ────────────────────────────────────────────────────────────
    #
    # A ban is an account status, so it is resolved and invalidated here
    # rather than through `BanRepository` from elsewhere — a ban issued
    # around the cache would stay invisible for a TTL.

    async def ban(
        self,
        player_id: PlayerID,
        /, *,
        reason:    str,
        banned_by: PlayerID,
    ) -> BannedPlayer:
        """
        Ban a Discord ID, or revise an existing ban.

        Deletes nothing: the account and its collection stay intact and
        untouchable, so `unban` restores access. Removing the data is
        `purge`, as a separate act.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord user ID to ban. Need not be registered.
        banned_by : `PlayerID`
            The admin issuing the ban.

        Returns
        -------
        `BannedPlayer`
            The ban record.
        """
        ban = await self._bans.ban(
            player_id, reason=reason, banned_by=banned_by
        )

        self._cache.invalidate(player_id)
        LOG.warning(
            "Player %s banned by %s: %s", player_id, banned_by, reason
        )
        return ban

    async def unban(self, player_id: PlayerID, /) -> bool:
        """
        Lift a ban.

        Returns
        -------
        `bool`
            True if a ban was lifted, False if the ID was not banned.
        """
        lifted = await self._bans.unban(player_id)

        self._cache.invalidate(player_id)
        if lifted:
            LOG.info("Player %s unbanned.", player_id)
        return lifted

    async def get_ban(self, player_id: PlayerID, /) -> BannedPlayer | None:
        """
        Return the ban record for a Discord ID.

        Returns
        -------
        `BannedPlayer` | `None`
            The record, or `None` if the ID is not banned.
        """
        return await self._bans.get_ban(player_id)

    # ── Administration ────────────────────────────────────────────────────────
    #
    # The self-service methods above guard on status because a player
    # drove them. These are for the admin extension, which has already
    # decided — so they report what happened instead of refusing, and let
    # the caller build its own message from the result.

    async def force_delete(self, player_id: PlayerID, /) -> Player | None:
        """
        Soft-delete an account on an admin's behalf, whatever its status.

        Returns
        -------
        `Player` | `None`
            The soft-deleted player, or `None` if no account exists for
            that ID. Reports rather than raises, so an admin command can
            say "no such player".
        """
        player = await self._players.soft_delete(player_id)

        self._cache.invalidate(player_id)
        if player is not None:
            LOG.info("Player %s soft-deleted by an admin.", player_id)
        return player

    async def force_restore(self, player_id: PlayerID, /) -> Player | None:
        """
        Restore an account on an admin's behalf, whatever its status.

        Returns
        -------
        `Player` | `None`
            The restored player, or `None` if no account exists for that
            ID.
        """
        player = await self._players.restore(player_id)

        self._cache.invalidate(player_id)
        if player is not None:
            LOG.info("Player %s restored by an admin.", player_id)
        return player

    async def force_purge(self, player_id: PlayerID, /) -> bool:
        """
        Permanently delete an account on an admin's behalf, whatever its
        status.

        Returns
        -------
        `bool`
            True if an account was purged, False if none existed.
        """
        status   = await self.get_status(player_id)
        existed  = await self._account_exists(player_id, status)

        if existed:
            await self._players.delete(player_id)
            LOG.warning(
                "Player %s permanently purged by an admin — irreversible.",
                player_id,
            )

        self._cache.invalidate(player_id)
        return existed
