from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload

from database.models import (
    PlayerLevel,
    PlayerPity,
    Player,
)
from ..repository import SoftDeleteRepository

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import PlayerID
    from database.types import (
        PlayerRelation,
        RelationMap,
    )


__all__ = (
    "PlayerRepository",
)


class PlayerRepository(
    SoftDeleteRepository[Player, "PlayerID"]
):
    """
    Data access layer for Player models.

    A player row is barely anything on its own — a Discord ID and three
    timestamps. What matters is the unit it anchors: a level record, a
    pity counter, the balances, and every copy the player owns. `register`
    is the sanctioned path that composes that unit, the way
    `CopyRepository.issue` is for a copy; the inherited `create` remains a
    raw insert for tests and admin tooling that want the bare row.

    Soft delete is the normal path
    ------------------------------
    `soft_delete` stamps `deleted_at` and leaves everything else exactly
    where it was, which is what makes `/restore` a one-column write
    rather than a reconstruction: a deleted player's copies, balances, XP
    and pity are all still there and still theirs. Nothing holds a
    RESTRICT against a player, so `RESTRICTED_BY` is None and `delete` is
    a genuine, irreversible purge — every child foreign key carries
    `ondelete="CASCADE"`, so the database takes the state with the row
    and `_before_delete` has nothing to sweep.

    Two things deliberately survive a purge. `DrawHistory` holds plain
    IDs with no foreign key, so the log of what happened outlives the
    account it happened to; and `BannedPlayer` likewise, so purging an
    account cannot launder a ban.

    What is not created here
    ------------------------
    `register` writes the level and pity rows, because both are
    one-to-one and read on essentially every turn — a draw asks for the
    pity count before it rolls. It does *not* write balance rows. There
    are nine currencies and a new player has a real balance in one or
    two of them, so `BalanceRepository` creates each row on the first
    write that needs it. See `BalanceRepository` for why that is safe.

    No business logic — raw data access only. Whether a player *may*
    register, restore or be purged is the account service's question.
    """

    MODEL: ClassVar[type[Player]] = Player

    ENTITY:        ClassVar[str] = "player"
    RESTRICTED_BY: ClassVar[str | None] = None

    # Registration order. Every multi-row read here is either a sweep or
    # an admin listing, and both want oldest accounts first.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("created_at",)

    RELATIONS: ClassVar[RelationMap] = {
        "cards":    lambda: selectinload(Player.cards),
        "level":    lambda: selectinload(Player.level),
        "balances": lambda: selectinload(Player.balances),
        "pity":     lambda: selectinload(Player.pity),
    }

    # ── Create ────────────────────────────────────────────────────────────────

    async def register(self, player_id: PlayerID, /) -> Player:
        """
        Create a player and the state that must exist from the first
        turn.

        Writes the Player row, its PlayerLevel and its PlayerPity as one
        flush. Balances are not written — `BalanceRepository` creates each
        currency's row on first use.

        Named `register` rather than `create` because it is not a raw
        insert: it composes rows the caller neither names nor supplies.
        `create` is still inherited for the cases that want only the
        player row.

        Flushes but does not commit — the caller owns the transaction.

        Parameters
        ----------
        player_id : `PlayerID`
            The player's Discord user ID.

        Returns
        -------
        `Player`
            The newly created player.
        """
        player = Player(id=player_id)
        self.session.add_all((
            player,
            PlayerLevel(player_id=player_id, total_xp=0),
            PlayerPity(player_id=player_id, count=0),
        ))
        await self.session.flush()
        return player

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def exists(self, player_id: PlayerID, /) -> bool:
        """
        Return whether an active player row exists for this ID.

        A soft-deleted player is not visible here — `_scope()` excludes
        them — so this answers "is this an account in good standing",
        which is what every caller of it means. Use `get_deleted` for the
        other case.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to check.

        Returns
        -------
        `bool`
            True if an active player has that ID.
        """
        return await self._count(Player.id == player_id) > 0

    async def get_deleted_before(
        self,
        cutoff: datetime,
        /, *,
        limit:  int | None = None,
    ) -> list[Player]:
        """
        Return soft-deleted players whose deletion predates a cutoff.

        The read the retention sweep is built on: "deleted long enough
        ago to be past the window". Ordered oldest-first by `ORDER_BY`, so
        a capped sweep takes the longest-expired accounts rather than an
        arbitrary subset.

        Parameters
        ----------
        cutoff : `datetime`
            Only players deleted strictly before this timestamp are
            returned.
        limit : `int` | `None`
            Maximum players to return. None means every match.

        Returns
        -------
        `list[Player]`
            Matching players, or an empty list.
        """
        return await self._fetch_all(
            self._paginated(
                self._ordered(
                    self._select_deleted().where(Player.deleted_at < cutoff)
                ),
                limit=limit,
            )
        )

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_deleted_before(self, cutoff: datetime, /) -> int:
        """
        Return how many soft-deleted players predate a cutoff.

        The companion to `get_deleted_before`: a capped sweep cannot
        report how much is left to do, and the sweep's own log line wants
        to say so.

        Parameters
        ----------
        cutoff : `datetime`
            Only players deleted strictly before this timestamp are
            counted.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count_deleted(Player.deleted_at < cutoff)
