from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.orm import selectinload
from sqlalchemy import (
    select,
    func,
)

from lib.short_code import ShortCode
from lib.types import PrintID

from database.models import (
    PrintSequence,
    CardCopy,
)

from ..repository import SoftDeleteRepository

if TYPE_CHECKING:
    from sqlalchemy import ColumnExpressionArgument
    from lib.types import (
        PlayerID,
        CardID,
        CopyID,
    )
    from lib.enums import (
        CopySource,
        CopyGrade,
    )
    from database.types import (
        CopyRelation,
        RelationMap,
    )


class CopyRepository(
    SoftDeleteRepository[CardCopy, "CopyID"]
):
    """
    Data access layer for CardCopy models — the player-owned instances of
    a print.

    Unlike the catalog repositories, copies are written at runtime rather
    than by the sync pipeline, and creating one is more than an insert: a
    copy claims the next global sequence number for its print and a tag
    unique within its owner's collection. `issue` is the sanctioned path
    for that; the inherited `create` remains a raw insert for tests and
    admin tooling that supply every column itself.

    Ownership
    ---------
    Copies are inherently player-owned, so most reads take an optional
    `player_id` to scope to one collection. Passing None is a deliberate
    cross-player query — global print rarity, admin tooling — not the
    common case.

    Nothing holds a RESTRICT against a copy, so `RESTRICTED_BY` is None;
    copies are removed either by soft delete or by cascade from their
    player.

    No business logic — raw data access only.
    """

    MODEL:         ClassVar[type[CardCopy]] = CardCopy
    ENTITY:        ClassVar[str] = "copy"
    RESTRICTED_BY: ClassVar[str | None] = None
    ORDER_BY:      ClassVar[tuple[str, ...]] = ("obtained_at",)
    RELATIONS:     ClassVar[RelationMap] = {
        "print":  lambda: selectinload(CardCopy.print),
        "card":   lambda: selectinload(CardCopy.card),
        "player": lambda: selectinload(CardCopy.player),
    }

    # ── Helpers ───────────────────────────────────────────────────────────────
    #
    # `_scope()` already restricts every inherited read, filter and count
    # to active rows — the old `_select_copies` / `_select_deleted_copies`
    # pair is gone. These name the two optional narrowings that most copy
    # queries share; the clause-building itself is `Repository._eq`, which
    # every repository's optional filters now go through.

    def _owned_by(
        self,
        player_id: PlayerID | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional owner filter as clauses.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            The owner to scope to, or None for every player.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `player_id` is None.
        """
        return self._eq(CardCopy.player_id, player_id)

    def _from_source(
        self,
        source: CopySource | None,
    ) -> tuple[ColumnExpressionArgument[bool], ...]:
        """
        Render an optional provenance filter as clauses.

        Parameters
        ----------
        source : `CopySource` | `None`
            The source to filter by, or None for any.

        Returns
        -------
        `tuple[ColumnExpressionArgument[bool], ...]`
            One clause, or none when `source` is None.
        """
        return self._eq(CardCopy.source, source)

    # ── Create ────────────────────────────────────────────────────────────────

    async def issue(
        self,
        *,
        player_id: PlayerID,
        print_id:  PrintID,
        card_id:   CardID,
        source:    CopySource,
    ) -> CardCopy:
        """
        Issue a new copy of a print to a player.

        Claims the print's next sequence number and a tag unique within
        the player's collection, then inserts the row. Returns the bare
        CardCopy — callers needing card or print display data should
        resolve it through Catalog rather than a second query.

        Named `issue` rather than `create` because it is not a raw
        insert: it allocates two pieces of identity that the caller
        cannot supply. `create` is still inherited for the cases that
        genuinely want to specify everything.

        Parameters
        ----------
        player_id : `PlayerID`
            The player receiving the copy.
        print_id : `PrintID`
            The print being copied.
        card_id : `CardID`
            The card that print belongs to.
        source : `CopySource`
            How the copy was obtained.

        Returns
        -------
        `CardCopy`
            The newly issued copy.
        """
        return await super().create(
            player_id      = player_id,
            originator_id  = player_id,
            print_id       = print_id,
            card_id        = card_id,
            source         = source,
            print_sequence = await self._next_sequence(print_id),
            tag            = await self._next_tag(player_id),
        )

    async def _next_sequence(self, print_id: PrintID) -> int:
        """
        Claim and return the next sequence number for a print.

        Creates the counter row on first use. `SELECT ... FOR UPDATE`
        serialises concurrent claims on an existing counter; on SQLite it
        is a no-op, and the very first claim for a print is still a race
        two transactions could both lose to a primary-key conflict. Both
        are acceptable while copies are issued one draw at a time — the
        fix, if that changes, is a dialect upsert
        (`INSERT ... ON CONFLICT DO UPDATE ... RETURNING`).

        Parameters
        ----------
        print_id : `PrintID`
            The print to claim a sequence number for.

        Returns
        -------
        `int`
            The claimed sequence number, counting from 1.
        """
        result = await self.session.execute(
            select(PrintSequence)
            .where(PrintSequence.print_id == print_id)
            .with_for_update()
        )
        counter = result.scalar_one_or_none()

        if counter is None:
            self.session.add(PrintSequence(print_id=print_id, last_sequence=1))
            await self.session.flush()
            return 1

        counter.last_sequence += 1
        await self.session.flush()
        return counter.last_sequence

    async def _next_tag(self, player_id: PlayerID) -> ShortCode:
        """
        Generate a tag unique within a player's collection.

        Tries a random code first and falls back to exhaustive generation
        once it collides. Checked against *every* row the player owns,
        deleted ones included — `uq_copy_player_tag` is a plain UNIQUE
        constraint and does not care that a row is soft-deleted, so a
        check scoped to active copies alone would hand back a tag the
        insert then rejects.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to generate a tag for.

        Returns
        -------
        `ShortCode`
            A tag not already used by that player.
        """
        taken = await self._tags_in_use(player_id)
        tag = ShortCode.generate()
        if tag in taken:
            tag = ShortCode.generate_unique(taken)
        return tag

    async def _tags_in_use(self, player_id: PlayerID) -> set[ShortCode]:
        """
        Return every tag a player holds, across active and soft-deleted
        copies.

        Deliberately bypasses `_scope()` — see `_next_tag`.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read tags for.

        Returns
        -------
        `set[ShortCode]`
            The tags in use.
        """
        result = await self.session.execute(
            select(CardCopy.tag).where(CardCopy.player_id == player_id)
        )
        return {ShortCode(tag) for tag in result.scalars().all()}

    # ── Retrieve [Single] ─────────────────────────────────────────────────────

    async def get_by_tag(
        self,
        player_id: PlayerID,
        tag:       ShortCode,
        /, *,
        load:      list[CopyRelation] | None = None,
    ) -> CardCopy | None:
        """
        Return a player's copy by its tag.

        Tags are unique per player, not globally, so both are required.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        tag : `ShortCode`
            The tag to look up.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `CardCopy` | `None`
            The matching copy, or None if not found.
        """
        return await self._fetch_one(
            self._select()
            .where(CardCopy.player_id == player_id, CardCopy.tag == tag)
            .options(*self._load_options(load))
        )

    async def get_newest(
        self,
        player_id: PlayerID,
        /, *,
        load:      list[CopyRelation] | None = None,
    ) -> CardCopy | None:
        """
        Return the copy a player obtained most recently.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `CardCopy` | `None`
            The newest copy, or None if the player owns none.
        """
        return await self._fetch_one(
            self._select()
            .where(CardCopy.player_id == player_id)
            .options(*self._load_options(load))
            .order_by(CardCopy.obtained_at.desc())
            .limit(1)
        )

    async def get_oldest(
        self,
        player_id: PlayerID,
        /, *,
        load:      list[CopyRelation] | None = None,
    ) -> CardCopy | None:
        """
        Return the copy a player has held longest.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `CardCopy` | `None`
            The oldest copy, or None if the player owns none.
        """
        return await self._fetch_one(
            self._select()
            .where(CardCopy.player_id == player_id)
            .options(*self._load_options(load))
            .order_by(CardCopy.obtained_at.asc())
            .limit(1)
        )

    # ── Retrieve [Many] ───────────────────────────────────────────────────────

    async def get_by_player(
        self,
        player_id: PlayerID,
        /, *,
        source:    CopySource | None = None,
        load:      list[CopyRelation] | None = None,
    ) -> list[CardCopy]:
        """
        Return every active copy a player owns.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        source : `CopySource` | `None`
            Filter by provenance. None applies no filter.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardCopy]`
            Matching copies ordered oldest first, or an empty list.
        """
        return await self._fetch_where(
            CardCopy.player_id == player_id,
            *self._from_source(source),
            load=load,
        )

    async def get_by_print(
        self,
        print_id:  PrintID,
        /, *,
        player_id: PlayerID | None = None,
        source:    CopySource | None = None,
        load:      list[CopyRelation] | None = None,
    ) -> list[CardCopy]:
        """
        Return every active copy of a print.

        Parameters
        ----------
        print_id : `PrintID`
            The print to read copies of.
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        source : `CopySource` | `None`
            Filter by provenance.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardCopy]`
            Matching copies ordered oldest first, or an empty list.
        """
        return await self._fetch_where(
            CardCopy.print_id == print_id,
            *self._owned_by(player_id),
            *self._from_source(source),
            load=load,
        )

    async def get_by_card(
        self,
        card_id:   CardID,
        /, *,
        player_id: PlayerID | None = None,
        source:    CopySource | None = None,
        load:      list[CopyRelation] | None = None,
    ) -> list[CardCopy]:
        """
        Return every active copy of a card, across all of its prints.

        Parameters
        ----------
        card_id : `CardID`
            The card to read copies of.
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        source : `CopySource` | `None`
            Filter by provenance.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardCopy]`
            Matching copies ordered oldest first, or an empty list.
        """
        return await self._fetch_where(
            CardCopy.card_id == card_id,
            *self._owned_by(player_id),
            *self._from_source(source),
            load=load,
        )

    async def get_graded(
        self,
        *,
        player_id: PlayerID | None = None,
        grade:     CopyGrade | None = None,
        load:      list[CopyRelation] | None = None,
    ) -> list[CardCopy]:
        """
        Return every active copy that has been graded.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        grade : `CopyGrade` | `None`
            Narrow to a single grade. None returns every graded copy.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardCopy]`
            Matching copies ordered oldest first, or an empty list.
        """
        graded = (
            (CardCopy.grade == grade,)
            if grade is not None
            else (CardCopy.grade.is_not(None),)
        )
        return await self._fetch_where(
            *graded, *self._owned_by(player_id), load=load
        )

    async def get_deleted_by_player(
        self,
        player_id: PlayerID,
        /, *,
        load:      list[CopyRelation] | None = None,
    ) -> list[CardCopy]:
        """
        Return every soft-deleted copy a player owns.

        The counterpart to `get_by_player`, for restore tooling.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        load : `list[CopyRelation]` | `None`
            Relations to eagerly load.

        Returns
        -------
        `list[CardCopy]`
            Matching copies ordered oldest first, or an empty list.
        """
        return await self._fetch_all(
            self._ordered(
                self._select_deleted().where(CardCopy.player_id == player_id)
            )
            .options(*self._load_options(load))
        )

    # ── Tags ──────────────────────────────────────────────────────────────────

    async def get_tags(self, player_id: PlayerID, /) -> set[ShortCode]:
        """
        Return the tags of a player's active copies.

        For lookup and display. Tag *allocation* uses `_tags_in_use`,
        which also counts soft-deleted rows.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `set[ShortCode]`
            The tags, or an empty set.
        """
        result = await self.session.execute(
            self._select()
            .where(CardCopy.player_id == player_id)
            .with_only_columns(CardCopy.tag)
        )
        return {ShortCode(tag) for tag in result.scalars().all()}

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_by_player(
        self,
        player_id: PlayerID,
        /, *,
        source:    CopySource | None = None,
    ) -> int:
        """
        Return how many active copies a player owns.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        source : `CopySource` | `None`
            Filter by provenance.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            CardCopy.player_id == player_id, *self._from_source(source)
        )

    async def count_by_print(
        self,
        print_id:  PrintID,
        /, *,
        player_id: PlayerID | None = None,
        source:    CopySource | None = None,
    ) -> int:
        """
        Return how many active copies of a print exist.

        Parameters
        ----------
        print_id : `PrintID`
            The print to count copies of.
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        source : `CopySource` | `None`
            Filter by provenance.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            CardCopy.print_id == print_id,
            *self._owned_by(player_id),
            *self._from_source(source),
        )

    async def count_by_card(
        self,
        card_id:   CardID,
        /, *,
        player_id: PlayerID | None = None,
        source:    CopySource | None = None,
    ) -> int:
        """
        Return how many active copies of a card exist, across all of its
        prints.

        Parameters
        ----------
        card_id : `CardID`
            The card to count copies of.
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        source : `CopySource` | `None`
            Filter by provenance.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(
            CardCopy.card_id == card_id,
            *self._owned_by(player_id),
            *self._from_source(source),
        )

    async def count_graded(
        self,
        *,
        player_id: PlayerID | None = None,
        grade:     CopyGrade | None = None,
    ) -> int:
        """
        Return how many active copies have been graded.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one owner. None spans every player.
        grade : `CopyGrade` | `None`
            Narrow to a single grade.

        Returns
        -------
        `int`
            The count.
        """
        graded = (
            (CardCopy.grade == grade,)
            if grade is not None
            else (CardCopy.grade.is_not(None),)
        )
        return await self._count(*graded, *self._owned_by(player_id))

    async def counts_by_print(
        self,
        player_id: PlayerID,
        /,
    ) -> dict[PrintID, int]:
        """
        Return how many copies of each print a player holds.

        One query for a player's whole collection, grouped in the
        database. The alternative is `count_by_print` per print, which
        is a round trip per integer and what the binder would otherwise
        pay on every card page.

        Nothing is joined. A caller resolves each print against
        `Catalog`, which already holds it along with the card, set,
        expansion and series above it, so the names a page renders cost
        no query. `DrawHistoryRepository.count_by_card_ids` takes the
        same position for the same reason.

        Every lifecycle state counts. A copy committed to a trade or
        listed on the marketplace is still owned, and no other count
        method here filters on `state` either.

        Returns a mapping rather than the ordered pairs its draw-history
        counterparts return: those answer "what is drawn most" and are
        read top-down, while this one is read by key.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `dict[PrintID, int]`
            Copies held, keyed by print. Only prints the player holds
            appear, each with a count of at least one, so a player who
            owns nothing gets an empty mapping.
        """
        query = (
            select(CardCopy.print_id, func.count().label("copies"))
            .where(*self._scope(), CardCopy.player_id == player_id)
            .group_by(CardCopy.print_id)
        )
        result = await self.session.execute(query)
        return {
            PrintID(print_id): copies
            for print_id, copies in result.all()
        }

    async def count_distinct_cards(
        self,
        player_id: PlayerID,
        /, *,
        source:    CopySource | None = None,
    ) -> int:
        """
        Return how many different cards a player's active copies cover.

        Counts cards, not copies: three copies of one card answer 1.
        That is the numerator of collection completion, where
        `count_by_player` is the size of the pile.

        Written as its own query rather than through `_count(distinct=
        True)`, which counts distinct primary keys and so would answer
        the same as `count_by_player`.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        source : `CopySource` | `None`
            Filter by provenance.

        Returns
        -------
        `int`
            The count.
        """
        query = select(func.count(func.distinct(CardCopy.card_id))).where(
            *self._scope(),
            CardCopy.player_id == player_id,
            *self._from_source(source),
        )
        result = await self.session.execute(query)
        return result.scalar_one()
