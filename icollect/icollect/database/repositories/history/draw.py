from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from datetime import (
    date,
    UTC,
)

from sqlalchemy import (
    select,
    insert,
    func,
)

from database.models import (
    PokedexNumber,
    DrawHistory,
)
from ..repository import AppendOnlyRepository

if TYPE_CHECKING:
    from collections.abc import (
        Collection,
        Sequence,
        Mapping,
    )
    from datetime import (
        datetime,
        tzinfo,
    )
    from lib.types import (
        PlayerID,
        PrintID,
        CardID,
        CopyID,
    )


__all__ = (
    "DrawHistoryRepository",
)


class DrawHistoryRepository(
    AppendOnlyRepository[DrawHistory, int]
):
    """
    Data access layer for the draw log.

    Append-only: `record` writes one entry and `record_many` writes a
    batch of them, everything else reads. There is no update and no
    delete, because a draw that happened cannot stop having happened —
    see `AppendOnlyRepository`.

    Every read here comes back newest-first, which is what makes `limit` a
    meaningful argument rather than an arbitrary truncation: the draw
    system's recency windows are "the last n draws", and a window read in
    the wrong order would exclude the wrong cards.

    No business logic — raw data access only. What counts as "recent",
    which draws are eligible, and what a pity counter does with any of it
    belong to the draw service.
    """

    MODEL: ClassVar[type[DrawHistory]] = DrawHistory

    # ── Write ─────────────────────────────────────────────────────────────────

    async def record(
        self,
        *,
        player_id: PlayerID,
        print_id:  PrintID,
        card_id:   CardID,
        copy_id:   CopyID,
        pool_id:   str,
        odds:      float | None = None,
        was_pity:  bool | None = None,
    ) -> DrawHistory:
        """
        Record a draw.

        Named `record` rather than `create` because the log is the record:
        a caller is stating that an event occurred, not constructing a row
        it might later revise.

        Parameters
        ----------
        player_id : `PlayerID`
            Who drew.
        print_id : `PrintID`
            The print that was drawn.
        card_id : `CardID`
            The card that print belongs to.
        copy_id : `CopyID`
            The copy the draw created.
        pool_id : `str`
            The pool the print came from.
        odds : `float` | `None`
            The print's odds in that pool at roll time. Optional because
            neither this value nor the next is recoverable later — a
            caller that does not know them records None rather than a
            guess. See `DrawHistory` for why.
        was_pity : `bool` | `None`
            Whether the pity pool produced this draw.

        Returns
        -------
        `DrawHistory`
            The written entry.
        """
        return await self.create(
            player_id = player_id,
            print_id  = print_id,
            card_id   = card_id,
            copy_id   = copy_id,
            pool_id   = pool_id,
            odds      = odds,
            was_pity  = was_pity,
        )

    async def record_many(
        self,
        entries: Sequence[Mapping[str, object]],
    ) -> int:
        """
        Record a batch of draws in one write.

        What `DrawService.flush` uses to drain the draw buffer. A core
        `insert` with a list of parameter sets rather than `add_all`,
        because the unit of work would build a mapped instance per row
        and the identities it assigns are of no use to a log nothing
        reads back.

        Every mapping must carry the same keys, which is what lets the
        driver send one statement. Each is the keyword set `record`
        takes, plus `drawn_at`: left out, that column falls to its
        server default and the whole batch is dated to whenever the
        flush ran rather than to the draws themselves.

        Parameters
        ----------
        entries : `Sequence[Mapping[str, object]]`
            Column values per entry, all with identical keys.

        Returns
        -------
        `int`
            How many entries were written. Zero for an empty batch,
            which costs no query.
        """
        if not entries:
            return 0

        await self.session.execute(insert(self.MODEL), list(entries))
        return len(entries)

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_history(
        self,
        *,
        player_id: PlayerID | None = None,
        pool_id:   str | None = None,
        card_ids:  set[CardID] | None = None,
        limit:     int | None = None,
        offset:    int | None = None,
    ) -> list[DrawHistory]:
        """
        Return draw entries, newest first.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one player. None spans every player, which is what a
            global recency window wants.
        pool_id : `str` | `None`
            Scope to one pool. None spans every pool.
        card_ids : `set[CardID]` | `None`
            Restrict results to draws matching these card IDs.
            None disables the filter; an empty set returns no entries.
        limit : `int` | `None`
            Maximum entries. None means the whole log.
        offset : `int` | `None`
            Entries to skip first, for paging.

        Returns
        -------
        `list[DrawHistory]`
            Matching entries, newest first, or an empty list.
        """
        if card_ids is not None and not card_ids:
            return []
        
        return await self._fetch_where(
            *self._eq(DrawHistory.player_id, player_id),
            *self._eq(DrawHistory.pool_id, pool_id),
            *self._in(DrawHistory.card_id, card_ids),
            limit  = limit,
            offset = offset,
        )

    async def get_last_draw(
        self,
        player_id: PlayerID,
        /,
    ) -> DrawHistory | None:
        """
        Return a player's most recent draw.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read.

        Returns
        -------
        `DrawHistory` | `None`
            Their newest entry, or None if they have never drawn.
        """
        entries = await self.get_history(player_id=player_id, limit=1)
        return entries[0] if entries else None

    async def get_by_card(
        self,
        card_id:   CardID,
        /, *,
        player_id: PlayerID | None = None,
        limit:     int | None = None,
    ) -> list[DrawHistory]:
        """
        Return the draws that produced a given card, newest first.

        Parameters
        ----------
        card_id : `CardID`
            The card drawn.
        player_id : `PlayerID` | `None`
            Scope to one player. None spans every player.
        limit : `int` | `None`
            Maximum entries. None means every match.

        Returns
        -------
        `list[DrawHistory]`
            Matching entries, newest first, or an empty list.
        """
        return await self._fetch_where(
            DrawHistory.card_id == card_id,
            *self._eq(DrawHistory.player_id, player_id),
            limit=limit,
        )

    async def get_by_print(
        self,
        print_id:  PrintID,
        /, *,
        player_id: PlayerID | None = None,
        limit:     int | None = None,
    ) -> list[DrawHistory]:
        """
        Return the draws that produced a given print, newest first.

        Parameters
        ----------
        print_id : `PrintID`
            The print drawn.
        player_id : `PlayerID` | `None`
            Scope to one player. None spans every player.
        limit : `int` | `None`
            Maximum entries. None means every match.

        Returns
        -------
        `list[DrawHistory]`
            Matching entries, newest first, or an empty list.
        """
        return await self._fetch_where(
            DrawHistory.print_id == print_id,
            *self._eq(DrawHistory.player_id, player_id),
            limit=limit,
        )

    async def get_seen_card_ids(
        self,
        player_id: PlayerID,
        *,
        card_ids: set[CardID],
    ) -> set[CardID]:
        """Return matching card IDs the player has drawn at least once.

        Parameters
        ----------
        player_id : `PlayerID`
            Unique identifier of the player whose draw history is checked.
        card_ids : `set[CardID]`
            Card IDs to check against the player's draw history.
            An empty collection returns an empty set.

        Returns
        -------
        `set[CardID]`
            Distinct matching card IDs found in the player's draw history.
        """
        if not card_ids:
            return set()

        statement = (
            select(DrawHistory.card_id)
            .where(
                DrawHistory.player_id == player_id,
                *self._in(DrawHistory.card_id, card_ids),
            )
            .distinct()
        )

        result = await self.session.scalars(statement)
        return set(result.all())

    async def get_seen_pokedex(
        self,
        player_id: PlayerID,
        *,
        numbers:   Collection[int],
    ) -> set[int]:
        """
        Return which of these Pokédex numbers the player has drawn.

        Joins the log to `card_pokedex`, so a card carrying several
        numbers counts for each of them and a Pokémon drawn on any
        printing counts once. Scoped to the numbers asked about rather
        than reading the player's whole coverage: the widest set an
        achievement looks for is a generation, and nothing wants all
        1,025 at once.

        Reads written history only. A draw still sitting in
        `DrawBuffer` is not in it, so a set this draw completed is
        earned on the player's next action instead. Set coverage is
        permanent, so the only cost is a delay.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose log is read.
        numbers : `Collection[int]`
            The Pokédex numbers to look for. Empty returns an empty
            set.

        Returns
        -------
        `set[int]`
            The subset of `numbers` the player has drawn a card of.
        """
        if not numbers:
            return set()

        statement = (
            select(PokedexNumber.number)
            .join(
                DrawHistory,
                DrawHistory.card_id == PokedexNumber.card_id,
            )
            .where(
                DrawHistory.player_id == player_id,
                *self._in(PokedexNumber.number, numbers),
            )
            .distinct()
        )

        result = await self.session.scalars(statement)
        return set(result.all())

    async def get_draw_days(
        self,
        player_id: PlayerID,
        *,
        since:     datetime,
        zone:      tzinfo = UTC,
    ) -> set[date]:
        """
        Return the days on or after `since` the player drew on.

        The window is passed in because a day streak is judged over
        the days the definitions ask about, and the longest one on disk
        is a week.

        Reads written history only, like every read here. A draw still
        sitting in `DrawBuffer` is not in it, so the day of the draw
        being judged may be missing and the caller counts it in
        itself.

        Why the day is cut in Python and not in SQL
        -------------------------------------------
        This used to be `func.date(drawn_at)` with `DISTINCT`, which
        returned one row per day however many times the player drew on
        it. That is cheaper, and it can only ever cut the UTC day:
        `date()` sees the stored naive UTC value, and no amount of SQL
        can shift it by an offset that changes twice a year.

        So the timestamps come back and are folded here, which costs
        one row per draw inside the window rather than one per day. The
        window is a week of one player's draws, so the read is still
        small, and the alternative is a day boundary that is wrong for
        every player outside UTC. A fixed offset in SQL would be wrong
        for half the year instead, which is not an improvement.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose log is read.
        since : `datetime`
            The earliest moment to count. Compared against `drawn_at`.
        zone : `tzinfo`
            The zone each timestamp is converted into before its day is
            taken. Defaults to UTC, which is what a caller with no
            player zone to hand wants and what this always did.

        Returns
        -------
        `set[date]`
            Each day they drew on, in no order, as `zone` reads it.
        """
        statement = (
            select(DrawHistory.drawn_at)
            .where(
                DrawHistory.player_id == player_id,
                DrawHistory.drawn_at >= since,
            )
        )

        result = await self.session.scalars(statement)
        return {moment.astimezone(zone).date() for moment in result.all()}

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_player(self, player_id: PlayerID, /) -> int:
        """
        Return how many times a player has drawn.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to count for.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(DrawHistory.player_id == player_id)

    async def count_by_card_for_player(
        self,
        *,
        player_id: PlayerID,
        card_id:   CardID,
    ) -> int:
        """
        Return how many times a player has drawn a given card.

        Counts draws, not copies: a copy that was swapped away or deleted
        still counts, which is the point of asking the log rather than
        counting rows in `copies`.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to count for.
        card_id : `CardID`
            The card to count.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            DrawHistory.player_id == player_id,
            DrawHistory.card_id   == card_id,
        )

    async def count_by_print_for_player(
        self,
        *,
        player_id: PlayerID,
        print_id:  PrintID,
    ) -> int:
        """
        Return how many times a player has drawn a given print.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to count for.
        print_id : `PrintID`
            The print to count.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            DrawHistory.player_id == player_id,
            DrawHistory.print_id  == print_id,
        )

    async def count_by_pool(self, pool_id: str, /) -> int:
        """
        Return how many draws have come from a given pool.

        Parameters
        ----------
        pool_id : `str`
            The pool to count for.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(DrawHistory.pool_id == pool_id)

    # ── Aggregates ────────────────────────────────────────────────────────────
    #
    # Windowed by `id` rather than by `drawn_at`. The log's ids are
    # sequential in event order and indexed as the primary key, while
    # `drawn_at` carries no index — so "the last n draws" is a range scan
    # on the key instead of a table scan, and two draws in one transaction
    # can share a timestamp to the microsecond but never an id.

    async def latest_id(self) -> int:
        """
        Return the highest id in the log, or 0 when it is empty.

        Returns
        -------
        `int`
            The newest entry's id.
        """
        result = await self.session.execute(select(func.max(DrawHistory.id)))
        return result.scalar() or 0

    async def count_since(self, entry_id: int, /) -> int:
        """
        Return how many draws were logged after a given id.

        Parameters
        ----------
        entry_id : `int`
            The exclusive lower bound.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(DrawHistory.id > entry_id)

    async def count_drawers(self, *, since: int | None = None) -> int:
        """
        Return how many distinct players have drawn.

        Parameters
        ----------
        since : `int` | `None`
            Count only draws logged after this id. None counts the whole
            log.

        Returns
        -------
        `int`
            The number of distinct `player_id` values.
        """
        query = select(func.count(func.distinct(DrawHistory.player_id)))
        if since is not None:
            query = query.where(DrawHistory.id > since)

        result = await self.session.execute(query)
        return result.scalar_one()

    async def count_pity(self, *, since: int | None = None) -> int:
        """
        Return how many draws the pity pool produced.

        Rows written before `was_pity` existed hold NULL and are not
        counted — the honest reading of an unknown is "not known to be
        pity", not "was not pity".

        Parameters
        ----------
        since : `int` | `None`
            Count only draws logged after this id. None counts the whole
            log.

        Returns
        -------
        `int`
            The count.
        """
        where = [DrawHistory.was_pity.is_(True)]
        if since is not None:
            where.append(DrawHistory.id > since)

        return await self._count(*where)

    async def count_by_card_ids(
        self,
        *,
        since: int | None = None,
        limit: int | None = None,
    ) -> list[tuple[str, int]]:
        """
        Return draw counts per card, most-drawn first.

        Grouped in the database rather than tallied in Python, because the
        log grows without bound and only the top of this list is ever
        shown. Rarity is not joined: the caller resolves each card against
        the in-memory catalog, which already holds it.

        Parameters
        ----------
        since : `int` | `None`
            Count only draws logged after this id. None counts the whole
            log.
        limit : `int` | `None`
            Return at most this many rows. None returns every card drawn.

        Returns
        -------
        `list[tuple[str, int]]`
            `(card_id, draws)` pairs, descending by draws.
        """
        count = func.count().label("draws")
        query = (
            select(DrawHistory.card_id, count)
            .group_by(DrawHistory.card_id)
            .order_by(count.desc())
        )
        if since is not None:
            query = query.where(DrawHistory.id > since)
        if limit is not None:
            query = query.limit(limit)

        result = await self.session.execute(query)
        return [(row[0], row[1]) for row in result.all()]

    async def count_by_print_ids(
        self,
        *,
        since: int | None = None,
        limit: int | None = None,
    ) -> list[tuple[str, int]]:
        """
        Return draw counts per print, most-drawn first.

        The print-level counterpart of `count_by_card_ids`, and not
        derivable from it: a card with three variants is three prints, and
        which variant players actually pull is the figure a rarity table
        is tuned against.

        Parameters
        ----------
        since : `int` | `None`
            Count only draws logged after this id. None counts the whole
            log.
        limit : `int` | `None`
            Return at most this many rows. None returns every print drawn.

        Returns
        -------
        `list[tuple[str, int]]`
            `(print_id, draws)` pairs, descending by draws.
        """
        count = func.count().label("draws")
        query = (
            select(DrawHistory.print_id, count)
            .group_by(DrawHistory.print_id)
            .order_by(count.desc())
        )
        if since is not None:
            query = query.where(DrawHistory.id > since)
        if limit is not None:
            query = query.limit(limit)

        result = await self.session.execute(query)
        return [(row[0], row[1]) for row in result.all()]
