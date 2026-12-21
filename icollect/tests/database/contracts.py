"""
Reusable behaviour suites for content repositories.

Every content repository inherits its lifecycle from the base tiers in
`database.repositories.repository`, so each contract below is written once
against the shared method names and runs unchanged against all five.

Usage
-----
Subclass the contracts a repository honours and supply the fixtures they
build on::

    class TestSeriesLifecycle(
        CreateContract,
        ReadContract,
        UpdateContract,
        SoftDeleteContract,
        HardDeleteContract,
        CountContract,
        SearchContract,
        RelationContract,
    ):
        @pytest.fixture
        def repo(self, series_repo): return series_repo

        @pytest.fixture
        def make_row(self, make_series): return make_series

        @pytest.fixture
        def new_fields(self): ...

The contracts a repository subclasses are its declaration of which base
tiers it composes: `PrintRepository` omits `SearchContract` because it
omits `SearchableRepository`. A repository that deviates from a contract
overrides the single test covering the deviation — `xfail(strict=True)`
for a known bug, `skip` for a deliberate difference — rather than
opting out of the whole suite.
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Any, ClassVar

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import DetachedInstanceError

from database.errors import DeleteRestrictedError

from .helpers import ids

if TYPE_CHECKING:
    pass


__all__ = (
    "CreateContract",
    "ReadContract",
    "UpdateContract",
    "SoftDeleteContract",
    "HardDeleteContract",
    "CountContract",
    "SearchContract",
    "RelationContract",
)

# Adding a row whose primary key is already in the session's identity map
# trips a SAWarning before the flush ever reaches the database. The
# IntegrityError that follows is the behaviour under test; the warning is
# noise from how the test provokes it.
_IDENTITY_WARNING = "ignore::sqlalchemy.exc.SAWarning"


# ── Create ────────────────────────────────────────────────────────────────────

class CreateContract:
    """
    `create` inserts a row and hands it back.

    Requires the `repo`, `make_row` and `new_fields` fixtures.
    """

    async def test_create_returns_the_created_row(self, repo, new_fields) -> None:
        fields = new_fields()

        row = await repo.create(**fields)

        assert isinstance(row, repo.MODEL)
        assert row.id == fields["id"]

    async def test_create_persists_the_row(self, repo, new_fields) -> None:
        fields = new_fields()

        await repo.create(**fields)

        stored = await repo.get(fields["id"])
        assert stored is not None
        assert stored.id == fields["id"]

    async def test_create_leaves_the_row_active(self, repo, new_fields) -> None:
        row = await repo.create(**new_fields())

        assert row.deleted_at is None

    @pytest.mark.filterwarnings(_IDENTITY_WARNING)
    async def test_create_rejects_a_duplicate_id(
        self,
        repo,
        make_row,
        new_fields,
    ) -> None:
        existing = await make_row()

        with pytest.raises(IntegrityError):
            await repo.create(**new_fields(id=existing.id))


# ── Read ──────────────────────────────────────────────────────────────────────

class ReadContract:
    """
    Active rows are visible to `get` / `get_all`; soft-deleted rows only
    to `get_deleted` / `get_all_deleted`. Neither ever sees the other's
    rows.

    Requires the `repo` and `make_row` fixtures.
    """

    # Single row
    missing_id: ClassVar[Any] = "does-not-exist"


    async def test_get_returns_the_matching_row(self, repo, make_row) -> None:
        row = await make_row()

        found = await repo.get(row.id)

        assert found is not None
        assert found.id == row.id

    async def test_get_returns_none_for_an_unknown_id(self, repo) -> None:
        assert await repo.get(self.missing_id) is None

    async def test_get_ignores_soft_deleted_rows(self, repo, make_row) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        assert await repo.get(row.id) is None

    # Every row

    async def test_get_all_returns_every_row(self, repo, make_row) -> None:
        first, second = await make_row(), await make_row()

        assert ids(await repo.get_all()) == {first.id, second.id}

    async def test_get_all_excludes_soft_deleted_rows(self, repo, make_row) -> None:
        kept, removed = await make_row(), await make_row()
        await repo.soft_delete(removed.id)

        assert ids(await repo.get_all()) == {kept.id}

    async def test_get_all_returns_empty_when_there_are_no_rows(self, repo) -> None:
        assert await repo.get_all() == []

    # Soft-deleted rows

    async def test_get_deleted_returns_the_soft_deleted_row(
        self,
        repo,
        make_row,
    ) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        found = await repo.get_deleted(row.id)

        assert found is not None
        assert found.id == row.id
        assert found.deleted_at is not None

    async def test_get_deleted_ignores_active_rows(self, repo, make_row) -> None:
        row = await make_row()

        assert await repo.get_deleted(row.id) is None

    async def test_get_deleted_returns_none_for_an_unknown_id(self, repo) -> None:
        assert await repo.get_deleted(self.missing_id) is None

    async def test_get_all_deleted_returns_every_soft_deleted_row(
        self,
        repo,
        make_row,
    ) -> None:
        first, second = await make_row(), await make_row()
        await repo.soft_delete(first.id)
        await repo.soft_delete(second.id)

        assert ids(await repo.get_all_deleted()) == {first.id, second.id}

    async def test_get_all_deleted_excludes_active_rows(self, repo, make_row) -> None:
        active, removed = await make_row(), await make_row()
        await repo.soft_delete(removed.id)

        result = ids(await repo.get_all_deleted())

        assert result == {removed.id}
        assert active.id not in result

    async def test_get_all_deleted_returns_empty_when_nothing_is_deleted(
        self,
        repo,
        make_row,
    ) -> None:
        await make_row()

        assert await repo.get_all_deleted() == []


# ── Update ────────────────────────────────────────────────────────────────────

class UpdateContract:
    """
    `update` writes the given columns and nothing else.

    Requires the `repo` and `make_row` fixtures, plus an
    `update_field` / `update_value` pair naming a scalar column the
    suite may safely overwrite.
    """

    update_field: ClassVar[str] = "name"
    missing_id: ClassVar[Any] = "does-not-exist"

    update_value: ClassVar[Any] = "Renamed"

    async def test_update_changes_the_field(self, repo, make_row) -> None:
        row = await make_row()

        updated = await repo.update(row.id, **{self.update_field: self.update_value})

        assert updated is not None
        assert getattr(updated, self.update_field) == self.update_value

    async def test_update_persists_the_change(self, repo, make_row) -> None:
        row = await make_row()

        await repo.update(row.id, **{self.update_field: self.update_value})

        stored = await repo.get(row.id)
        assert getattr(stored, self.update_field) == self.update_value

    async def test_update_leaves_other_rows_alone(self, repo, make_row) -> None:
        target, bystander = await make_row(), await make_row()
        before = getattr(bystander, self.update_field)

        await repo.update(target.id, **{self.update_field: self.update_value})

        stored = await repo.get(bystander.id)
        assert getattr(stored, self.update_field) == before

    async def test_update_returns_none_for_an_unknown_id(self, repo) -> None:
        result = await repo.update(
            self.missing_id, **{self.update_field: self.update_value}
        )

        assert result is None

    async def test_update_ignores_soft_deleted_rows(self, repo, make_row) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        result = await repo.update(row.id, **{self.update_field: self.update_value})

        assert result is None


# ── Soft Delete ───────────────────────────────────────────────────────────────

class SoftDeleteContract:
    """
    `soft_delete` and `restore` move a row between the active and
    deleted views without ever removing it.

    Requires the `repo` and `make_row` fixtures.
    """

    # Soft delete
    missing_id: ClassVar[Any] = "does-not-exist"


    async def test_soft_delete_sets_deleted_at(
        self,
        session,
        repo,
        make_row,
    ) -> None:
        row = await make_row()

        await repo.soft_delete(row.id)

        await session.refresh(row)
        assert row.deleted_at is not None

    async def test_soft_delete_returns_the_deleted_row(self, repo, make_row) -> None:
        row = await make_row()

        result = await repo.soft_delete(row.id)

        assert result is not None
        assert result.id == row.id
        assert result.deleted_at is not None

    async def test_soft_delete_returns_none_for_an_unknown_id(self, repo) -> None:
        assert await repo.soft_delete(self.missing_id) is None

    async def test_soft_delete_hides_the_row_from_get(self, repo, make_row) -> None:
        row = await make_row()

        await repo.soft_delete(row.id)

        assert await repo.get(row.id) is None

    async def test_soft_delete_exposes_the_row_to_get_deleted(
        self,
        repo,
        make_row,
    ) -> None:
        row = await make_row()

        await repo.soft_delete(row.id)

        assert await repo.get_deleted(row.id) is not None

    async def test_soft_delete_leaves_other_rows_active(self, repo, make_row) -> None:
        removed, kept = await make_row(), await make_row()

        await repo.soft_delete(removed.id)

        assert await repo.get(kept.id) is not None

    async def test_soft_delete_is_idempotent(self, repo, make_row) -> None:
        row = await make_row()

        await repo.soft_delete(row.id)
        await repo.soft_delete(row.id)

        assert await repo.get_deleted(row.id) is not None

    # Restore

    async def test_restore_clears_deleted_at(self, repo, make_row) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        restored = await repo.restore(row.id)

        assert restored is not None
        assert restored.id == row.id
        assert restored.deleted_at is None

    async def test_restore_makes_the_row_visible_again(self, repo, make_row) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        await repo.restore(row.id)

        assert await repo.get(row.id) is not None
        assert await repo.get_deleted(row.id) is None

    async def test_restore_of_an_active_row_is_a_noop(self, repo, make_row) -> None:
        row = await make_row()

        restored = await repo.restore(row.id)

        assert restored is not None
        assert restored.deleted_at is None

    async def test_restore_returns_none_for_an_unknown_id(self, repo) -> None:
        assert await repo.restore(self.missing_id) is None


# ── Hard Delete ───────────────────────────────────────────────────────────────

class HardDeleteContract:
    """
    `delete` removes the row outright, unless a child row holds a
    RESTRICT against it — in which case it raises
    `DeleteRestrictedError`.

    Requires the `repo`, `make_row` and `make_blocker` fixtures.
    `make_blocker` persists a child that holds a RESTRICT against the
    given row, or is None where nothing can.
    """

    missing_id: ClassVar[Any] = "does-not-exist"

    async def test_delete_removes_the_row(self, repo, make_row) -> None:
        row = await make_row()

        await repo.delete(row.id)

        assert await repo.get(row.id) is None
        assert await repo.get_deleted(row.id) is None

    async def test_delete_removes_a_soft_deleted_row(self, repo, make_row) -> None:
        row = await make_row()
        await repo.soft_delete(row.id)

        await repo.delete(row.id)

        assert await repo.get_deleted(row.id) is None

    async def test_delete_leaves_other_rows_alone(self, repo, make_row) -> None:
        removed, kept = await make_row(), await make_row()

        await repo.delete(removed.id)

        assert await repo.get(kept.id) is not None

    async def test_delete_of_an_unknown_id_is_a_noop(self, repo) -> None:
        await repo.delete(self.missing_id)

    async def test_delete_is_restricted_while_children_exist(
        self,
        repo,
        make_row,
        make_blocker,
    ) -> None:
        if make_blocker is None:
            pytest.skip(f"nothing holds a RESTRICT against {repo.ENTITY}")

        row = await make_row()
        await make_blocker(row)

        with pytest.raises(DeleteRestrictedError):
            await repo.delete(row.id)

    async def test_the_row_survives_a_restricted_delete(
        self,
        repo,
        make_row,
        make_blocker,
    ) -> None:
        if make_blocker is None:
            pytest.skip(f"nothing holds a RESTRICT against {repo.ENTITY}")

        row = await make_row()
        await make_blocker(row)

        with pytest.raises(DeleteRestrictedError):
            await repo.delete(row.id)

        assert await repo.get(row.id) is not None

    async def test_the_restriction_error_names_the_blocking_child(
        self,
        repo,
        make_row,
        make_blocker,
    ) -> None:
        if make_blocker is None:
            pytest.skip(f"nothing holds a RESTRICT against {repo.ENTITY}")

        row = await make_row()
        await make_blocker(row)

        with pytest.raises(DeleteRestrictedError) as raised:
            await repo.delete(row.id)

        # ENTITY / RESTRICTED_BY are declarations on the repository, not
        # strings retyped per method — this pins that the base wires the
        # right ones into the error.
        assert raised.value.entity == repo.ENTITY
        assert raised.value.referenced_by == repo.RESTRICTED_BY
        assert raised.value.entity_id == row.id


# ── Counts ────────────────────────────────────────────────────────────────────

class CountContract:
    """
    `count` counts active rows; `count_deleted` counts soft-deleted
    ones. Together they account for every row.

    Requires the `repo` and `make_row` fixtures.
    """

    async def test_count_counts_active_rows(self, repo, make_row) -> None:
        await make_row()
        await make_row()

        assert await repo.count() == 2

    async def test_count_is_zero_when_there_are_no_rows(self, repo) -> None:
        assert await repo.count() == 0

    async def test_count_excludes_soft_deleted_rows(self, repo, make_row) -> None:
        await make_row()
        removed = await make_row()
        await repo.soft_delete(removed.id)

        assert await repo.count() == 1

    async def test_count_deleted_counts_only_soft_deleted_rows(
        self,
        repo,
        make_row,
    ) -> None:
        await make_row()
        removed = await make_row()
        await repo.soft_delete(removed.id)

        assert await repo.count_deleted() == 1

    async def test_count_deleted_is_zero_when_nothing_is_deleted(
        self,
        repo,
        make_row,
    ) -> None:
        await make_row()

        assert await repo.count_deleted() == 0


# ── Search ────────────────────────────────────────────────────────────────────

class SearchContract:
    """
    `search` does a case-insensitive partial match over
    `SEARCH_FIELDS`, capped by `limit`, across active rows only.

    Requires the `repo` and `make_row` fixtures. Subclassing this is a
    repository's declaration that it composes `SearchableRepository`.
    """

    async def test_search_matches_a_partial_value(self, repo, make_row) -> None:
        field = repo.SEARCH_FIELDS[0]
        match = await make_row(**{field: "Findable Thing"})
        await make_row(**{field: "Unrelated"})

        assert ids(await repo.search("Findable")) == {match.id}

    async def test_search_is_case_insensitive(self, repo, make_row) -> None:
        row = await make_row(**{repo.SEARCH_FIELDS[0]: "Findable Thing"})

        assert row.id in ids(await repo.search("fInDaBlE"))

    async def test_search_matches_every_declared_field(self, repo, make_row) -> None:
        # SEARCH_FIELDS is a declaration, so the suite reads it rather
        # than being told which fields to expect. Searching a row by
        # each of its own declared columns must find it.
        row = await make_row()

        for field in repo.SEARCH_FIELDS:
            value = getattr(row, field)
            found = ids(await repo.search(str(value)[:-1]))
            assert row.id in found, f"searching by {field} did not match"

    async def test_search_excludes_soft_deleted_rows(self, repo, make_row) -> None:
        row = await make_row(**{repo.SEARCH_FIELDS[0]: "Findable Thing"})
        await repo.soft_delete(row.id)

        assert await repo.search("Findable") == []

    async def test_search_returns_empty_for_no_match(self, repo, make_row) -> None:
        await make_row()

        assert await repo.search("no-such-value") == []

    async def test_search_respects_the_limit(self, repo, make_row) -> None:
        field = repo.SEARCH_FIELDS[0]
        for index in range(3):
            await make_row(**{field: f"Shared Prefix {index}"})

        assert len(await repo.search("Shared Prefix", limit=2)) == 2

    async def test_search_orders_by_the_first_declared_field(
        self,
        repo,
        make_row,
    ) -> None:
        field = repo.SEARCH_FIELDS[0]
        charlie = await make_row(**{field: "Match Charlie"})
        alpha   = await make_row(**{field: "Match Alpha"})
        bravo   = await make_row(**{field: "Match Bravo"})

        result = await repo.search("Match")

        assert [row.id for row in result] == [alpha.id, bravo.id, charlie.id]


# ── Relations ─────────────────────────────────────────────────────────────────

class RelationContract:
    """
    `load=` eagerly loads exactly the relations it names.

    Detachment is the probe: an eagerly loaded relation survives being
    expunged from the session, an unloaded one raises
    `DetachedInstanceError`. Under asyncio a lazy load cannot silently
    paper over a missing `selectinload`, which is the bug this guards.

    Requires the `repo` fixture and a `related_row` fixture returning a
    persisted row whose every declared relation is populated.
    """

    async def test_load_eagerly_loads_each_declared_relation(
        self,
        session,
        repo,
        related_row,
    ) -> None:
        for relation in repo.RELATIONS:
            row = await repo.get(related_row.id, load=[relation])
            assert row is not None

            session.expunge_all()
            loaded = getattr(row, relation)

            assert loaded is not None, f"{relation} loaded as None"
            if isinstance(loaded, list):
                assert loaded, f"{relation} loaded empty — fixture did not populate it"

    async def test_relations_are_not_loaded_without_load(
        self,
        session,
        repo,
        related_row,
    ) -> None:
        relation = next(iter(repo.RELATIONS))

        row = await repo.get(related_row.id)
        session.expunge_all()

        with pytest.raises(DetachedInstanceError):
            getattr(row, relation)

    async def test_load_rejects_an_unknown_relation(self, repo, related_row) -> None:
        with pytest.raises(KeyError):
            await repo.get(related_row.id, load=["not_a_relation"])
