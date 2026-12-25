from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import (
    delete,
    func,
)

from ..repository import Repository

if TYPE_CHECKING:
    from typing import Any
    from sqlalchemy import ColumnExpressionArgument
    from lib.types import PlayerID


__all__ = (
    "PlayerStateRepository",
)


class PlayerStateRepository[Model](
    Repository[Model]
):
    """
    A table of per-player state keyed on `player_id` rather than on an
    `id` of its own.

    Balances, levels, pity counters and ban records are the same shape
    four times: the player's own ID *is* the key (or the leading half of
    a composite one), there is no surrogate `id` column, and a row is
    addressed by whose it is rather than by what it is. That rules out
    `CrudRepository`, whose every method resolves `MODEL.id` — a tier
    that would fail with `AttributeError` on first call here, not at
    import time.

    What the four do share is the awkward part, so it is stated once:

    Lazy rows
    ---------
    Every write is an upsert. A player who has never held gold has no
    gold row, and `+5 gold` has to mean "create it at 5" as readily as
    "add 5 to it" — otherwise onboarding must pre-create a row per
    currency per player, most of which stay at zero for the account's
    whole life. `_upsert` takes the insert values and the
    on-conflict assignment, derives the conflict target from the model's
    own primary key, and returns whatever column the caller asked for.

    Reads therefore have to treat a missing row as the zero value rather
    than as an error: `get_balance` on a player with no such row is 0,
    not None, because those are the same statement about the world.

    Lazy is not unbounded. Every table here but `banned_players` carries a
    foreign key to `players`, so an upsert for an ID that has never
    registered raises `IntegrityError` rather than quietly creating state
    for a player who does not exist. That is the intended guarantee — the
    row is created on demand, but only for a demand a real account made.

    Why upserts return columns, never rows
    --------------------------------------
    `RETURNING <entity>` on an upsert hands back whatever the session's
    identity map already holds for that primary key, *not* what the
    statement just wrote — so a second `add_xp` in one session returns
    the first call's total and every assertion downstream is quietly
    wrong. A plain re-read has the same problem for the same reason.

    So `_upsert` returns scalar columns, which bypass the identity map
    entirely, and any method that owes its caller a mapped row goes
    through `_fetch_fresh`, which re-reads with `populate_existing` and
    overwrites the cached instance in place.

    Deleted with the player
    -----------------------
    Every one of these foreign keys carries `ondelete="CASCADE"`, so a
    hard-deleted player takes their state with them without anything
    here being asked to. `clear` exists for the narrower case of
    resetting one player's rows while the player stays — admin tooling,
    tests — not as part of any delete path.

    `BannedPlayer` is the deliberate exception: no foreign key at all, so
    a ban outlives the account it was issued against. See
    `BanRepository`.

    Attributes
    ----------
    PLAYER_KEY : `str`
        Name of the column on `MODEL` holding the player's ID.
    """

    PLAYER_KEY: ClassVar[str] = "player_id"

    # ── Declaration ───────────────────────────────────────────────────────────

    def __init_subclass__(cls, **kwargs) -> None:
        """
        Check the player key alongside the columns the base tier
        validates.

        `PLAYER_KEY` is a string naming a column, so a typo would
        otherwise surface as an `AttributeError` from inside a read at
        runtime rather than at import.
        """
        super().__init_subclass__(**kwargs)

        model = getattr(cls, "MODEL", None)
        if model is None:
            return  # an intermediate tier, not a concrete repository

        key = getattr(cls, "PLAYER_KEY", None)
        if key is None or not hasattr(model, key):
            raise AttributeError(
                f"{cls.__name__}.PLAYER_KEY names {key!r}, which is not a "
                f"column on {model.__name__}"
            )

    # ── Internals ─────────────────────────────────────────────────────────────

    @property
    def _player_key(self):
        """The `MODEL` column holding the player's ID."""
        return getattr(self.MODEL, self.PLAYER_KEY)

    @property
    def _primary_key(self) -> list[str]:
        """
        The model's primary key column names, as the conflict target of
        an upsert.

        Read off the table rather than declared, so a composite key —
        `(player_id, currency)` — needs no restating and cannot fall out
        of step with the model.
        """
        return [column.name for column in self.MODEL.__table__.primary_key.columns]

    def _touched(self, assignments: dict[str, Any]) -> dict[str, Any]:
        """
        Add an `updated_at` bump to an on-conflict assignment.

        `TimestampMixin` refreshes `updated_at` through `onupdate`, which
        fires for an `UPDATE` statement and not for the update half of an
        upsert — so a row written this way would keep the timestamp of
        its insert forever unless it is set explicitly.

        Parameters
        ----------
        assignments : `dict[str, Any]`
            The columns the upsert assigns on conflict.

        Returns
        -------
        `dict[str, Any]`
            The same assignments, plus `updated_at` where the model has
            one.
        """
        if not hasattr(self.MODEL, "updated_at"):
            return assignments
        return {**assignments, "updated_at": func.now()}

    # ── Write ─────────────────────────────────────────────────────────────────

    async def _upsert(
        self,
        values:      dict[str, Any],
        *,
        on_conflict: dict[str, Any],
        returning:   ColumnExpressionArgument,
    ) -> Any:
        """
        Insert a row, or update it in place if it is already there, and
        return one column of the result.

        Parameters
        ----------
        values : `dict[str, Any]`
            Column values for the insert, including the whole primary
            key.
        on_conflict : `dict[str, Any]`
            Assignments applied when the row already exists. A column
            expression here reads the *existing* row, which is what makes
            `{"balance": PlayerBalance.balance + amount}` an increment.
        returning : `ColumnExpressionArgument`
            The column to return. A column, never the entity — see the
            class docstring.

        Returns
        -------
        `Any`
            The returned column's value, after the write.
        """
        result = await self.session.execute(
            insert(self.MODEL)
            .values(**values)
            .on_conflict_do_update(
                index_elements = self._primary_key,
                set_           = self._touched(on_conflict),
            )
            .returning(returning)
        )
        return result.scalar_one()

    async def clear(self, player_id: PlayerID, /) -> None:
        """
        Delete every row this repository holds for a player.

        Not part of any delete path — a hard-deleted player's state goes
        by database cascade. This is for resetting a player who stays.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose rows to delete.
        """
        await self.session.execute(
            delete(self.MODEL).where(self._player_key == player_id)
        )

    # ── Read ──────────────────────────────────────────────────────────────────

    async def _fetch_fresh(
        self,
        *where: ColumnExpressionArgument[bool],
    ) -> Model | None:
        """
        Read a single row, overwriting whatever the identity map holds
        for it.

        The read half of the upsert problem: a plain select after an
        upsert returns the session's cached instance with its
        pre-upsert column values. `populate_existing` refreshes that
        instance in place, so a caller holding an earlier reference sees
        the new values too.

        Parameters
        ----------
        *where : `ColumnExpressionArgument[bool]`
            Filters identifying the row.

        Returns
        -------
        `Model` | `None`
            The row as the database now has it, or None if there is none.
        """
        return await self._fetch_one(
            self._select()
            .where(*where)
            .execution_options(populate_existing=True)
        )

    async def _get_for(self, player_id: PlayerID, /) -> Model | None:
        """
        Read the single row a player has in this table.

        Protected rather than public because it is only meaningful where
        the player's ID is the *whole* primary key — levels, pity, bans.
        `PlayerBalance` has a row per currency, and this would raise
        `MultipleResultsFound` the moment a player held two.

        Goes through `_fetch_fresh`, so a row this session has already
        upserted reads back as the database has it rather than as the
        identity map remembers it. Every table here is upsert-written, so
        a plain read is never the safe default.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `Model` | `None`
            The row, or None if the player has none.
        """
        return await self._fetch_fresh(self._player_key == player_id)

    async def exists(self, player_id: PlayerID, /) -> bool:
        """
        Return whether this repository holds any row for a player.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to check.

        Returns
        -------
        `bool`
            True if at least one row exists.
        """
        return await self._count(self._player_key == player_id) > 0

    async def count_for(self, player_id: PlayerID, /) -> int:
        """
        Return how many rows this repository holds for a player.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to count for.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(self._player_key == player_id)
