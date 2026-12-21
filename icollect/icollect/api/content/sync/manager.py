from __future__ import annotations
from typing import TYPE_CHECKING, Any
from pathlib import Path
import logging

from pydantic import ValidationError

from lib.enums import SeriesEra, ContentScope
from database.repositories import (
    SeriesRepository,
    ExpansionRepository,
    SetRepository,
    CardRepository,
    PrintRepository,
)

from ..errors import (
    UndefinedCardRarityError,
    EntityValidationError,
    DuplicateEntityError,
    ContentSyncError,
    EntityError,
)
from .loader import ContentLoader, Entry
from .report import SyncReport
from .models import (
    ContentEntity,
    RawExpansion,
    RawSeries,
    RawPrint,
    RawCard,
    RawSet,
)

if TYPE_CHECKING:
    from database.types import AsyncSession

    from .config import SyncConfig


LOG = logging.getLogger(__name__)


class _Registry:
    """
    Tracks which entity IDs have been claimed, per scope, across the
    whole tree.

    v1 threaded four bare `set[str]` locals down through the call
    stack and paired each with a hand-passed `kind: str` label. This
    holds the same state behind one `claim` call that knows the scope
    from the entity itself, and remembers which file first used an ID
    so a duplicate can name both sides.
    """

    def __init__(self) -> None:
        self._claims: dict[ContentScope, dict[str, Path]] = {
            scope: {} for scope in ContentScope
        }

    def claim(self, scope: ContentScope, entity_id: str, origin: Path) -> None:
        """
        Claim an ID for a scope.

        Parameters
        ----------
        scope : `ContentScope`
            The scope the ID belongs to.
        entity_id : `str`
            The ID being claimed.
        origin : `Path`
            The file claiming it.

        Raises
        ------
        `DuplicateEntityError`
            If the ID was already claimed in this scope.
        """
        claimed = self._claims[scope]

        if entity_id in claimed:
            raise DuplicateEntityError(
                scope, entity_id, origin=origin, first_seen=claimed[entity_id]
            )

        claimed[entity_id] = origin


class _Existing:
    """
    A snapshot of what the database already holds, taken once at the
    start of a sync.

    v1 probed the database before every single write — a `get_*` per
    series, expansion, set and card, plus a `get_prints_by_card` per
    card. On the current data set that is roughly ten thousand round
    trips just to answer "does this row exist yet?".

    Five queries replace them. The repositories' `update_*` methods
    still re-select the row they're about to mutate, so this halves
    the query count on an unchanged catalogue rather than eliminating
    it — but it removes the probe entirely for inserts, and collapses
    the per-card prints lookup to a single query.

    Attributes
    ----------
    ids : `dict[ContentScope, set[str]]`
        IDs already present, per scope.
    prints : `dict[str, dict[str | None, str]]`
        Existing print IDs, keyed by card ID then variant.
    """

    __slots__ = ("ids", "prints")

    #: The scopes whose rows are keyed by a plain ID. Prints are keyed by
    #: (card, variant) instead, so they're tracked separately.
    ID_SCOPES = (
        ContentScope.SERIES,
        ContentScope.EXPANSION,
        ContentScope.SET,
        ContentScope.CARD,
    )

    def __init__(self) -> None:
        self.ids:    dict[ContentScope, set[str]] = {s: set() for s in self.ID_SCOPES}
        self.prints: dict[str, dict[str | None, str]] = {}

    def has(self, scope: ContentScope, entity_id: str) -> bool:
        """
        Whether a row already exists for this ID.

        Parameters
        ----------
        scope : `ContentScope`
            The scope to look in.
        entity_id : `str`
            The ID to check.

        Returns
        -------
        `bool`
            True if the row was present when the snapshot was taken,
            or has been inserted since.
        """
        return entity_id in self.ids[scope]

    def record(self, scope: ContentScope, entity_id: str) -> None:
        """
        Note a row this sync has just inserted, so a later lookup in
        the same run sees it.

        Parameters
        ----------
        scope : `ContentScope`
            The scope written to.
        entity_id : `str`
            The ID just inserted.
        """
        self.ids[scope].add(entity_id)


class ContentSync:
    """
    Syncs the YAML content tree into the database.

    The cascade is unchanged from v1 — series, then each series'
    expansions, then each expansion's sets, then each set's cards and
    their prints. What changed is everything around it.

    **Failure handling.** v1 mixed two incompatible styles: some
    checks raised `DuplicateEntityError`, others raised a bare
    `ValueError` that the matching `except DuplicateEntityError`
    never caught, so a duplicate ID crashed the sync no matter what
    `failure_scopes` said. Here every check raises an `EntityError`,
    and one `_handle` applies the configured policy to all of them.

    **Scope coverage.** v1's `ContentScope` had three members but the
    manager referenced `ContentScope.SET` and `ContentScope.PRINT` in
    seven places. Every set that reached `_sync_set_and_cards` hit an
    `AttributeError`, which means the v1 sync could not have completed
    a single set. Both scopes exist now, and each has real policy and
    logging behind it.

    **Blast radius.** v1 skipped an entire set — every card in it —
    when any one card had an undefined rarity, because the check
    raised on the first offender and the caller returned. Failures are
    attributed to the smallest entity responsible, so a bad card costs
    you that card.

    **Observability.** `sync` returns a `SyncReport` instead of None,
    warnings are no longer suppressed by `log_scopes`, and failures
    name the file they came from.

    Attributes
    ----------
    config : `SyncConfig`
        The sync settings.
    loader : `ContentLoader`
        Reads the source tree.
    """

    def __init__(self, session: AsyncSession, config: SyncConfig) -> None:
        self._session = session
        self.config   = config
        self.loader   = ContentLoader(config.source)

        self._series_repo    = SeriesRepository(session)
        self._expansion_repo = ExpansionRepository(session)
        self._set_repo       = SetRepository(session)
        self._card_repo      = CardRepository(session)
        self._print_repo     = PrintRepository(session)

        self._registry = _Registry()
        self._existing = _Existing()

    # ── Entry Point ───────────────────────────────────────────────────────────

    async def sync(self) -> SyncReport:
        """
        Sync the whole content tree, depth-first per series.

        Commits at the end, or rolls back on a dry run or an
        unrecoverable failure.

        Failures in a non-strict scope are collected rather than
        raised — the run finishes, the surviving data is committed,
        and the report carries the tally. Call
        `SyncReport.raise_for_failures` to treat a partial sync as an
        error instead.

        Returns
        -------
        `SyncReport`
            What happened: per-scope tallies, every failure collected,
            and every warning raised.

        Raises
        ------
        `ContentSourceError`
            If the content root or any source file is missing,
            unparseable, or malformed.
        `EntityError`
            If an entity in a scope listed in `failure_scopes` fails.
        `ContentSyncError`
            If `max_failures` was reached.
        """
        report = SyncReport(dry_run=self.config.dry_run)
        LOG.debug("Content sync starting — %s", self.config.describe())

        try:
            self.loader.verify_root()
            await self._prefetch()
            await self._sync_tree(report)
        except Exception:
            await self._session.rollback()
            LOG.exception("Content sync failed — rolled back")
            raise

        if self.config.dry_run:
            await self._session.rollback()
            LOG.info("Dry run — rolled back (no writes made)")
        else:
            await self._session.commit()
            report.committed = True

        level = logging.WARNING if report.failures else logging.INFO
        LOG.log(level, "Content sync finished — %s", report.summary())

        return report

    # ── Prefetch ──────────────────────────────────────────────────────────────

    async def _prefetch(self) -> None:
        """
        Load the IDs already in the database, in five queries, so the
        cascade doesn't have to probe per row.
        """
        existing = _Existing()

        existing.ids[ContentScope.SERIES]    = {r.id for r in await self._series_repo.get_all()}
        existing.ids[ContentScope.EXPANSION] = {r.id for r in await self._expansion_repo.get_all()}
        existing.ids[ContentScope.SET]       = {r.id for r in await self._set_repo.get_all()}
        existing.ids[ContentScope.CARD]      = {r.id for r in await self._card_repo.get_all()}

        for row in await self._print_repo.get_all():
            existing.prints.setdefault(row.card_id, {})[row.variant] = row.id

        self._existing = existing

        LOG.debug(
            "Prefetched existing rows — %s, %d carded prints",
            ", ".join(
                f"{len(existing.ids[scope])} {scope.plural.lower()}"
                for scope in _Existing.ID_SCOPES
            ),
            len(existing.prints),
        )

    # ── Cascade ───────────────────────────────────────────────────────────────

    async def _sync_tree(self, report: SyncReport) -> None:
        """
        Walk every series in the source tree.

        Parameters
        ----------
        report : `SyncReport`
            The report being built.
        """
        entries = self.loader.load_series()
        if not entries:
            report.warn(f"No series found in {self.config.source}")
            LOG.warning("No series found in %s", self.config.source)
            return

        for entry in entries:
            if self.config.is_excluded(entry.id):
                self._log(ContentScope.SERIES, "Excluding series %s", entry.id)
                report.skipped(ContentScope.SERIES)
                continue

            series = self._parse(RawSeries, entry, report)
            if series is None:
                continue

            await self._write_series(series, report)
            await self._sync_expansions(series, report)

    async def _sync_expansions(
        self, 
        series: RawSeries, 
        report: SyncReport
    ) -> None:
        """
        Sync every expansion belonging to one series.

        A series with a null `expansions_dir` has no expansion data
        authored yet. Its own row is already written, so there is
        nothing left to do and nothing worth warning about.

        Parameters
        ----------
        series : `RawSeries`
            The parsed parent series.
        report : `SyncReport`
            The report being built.
        """
        if series.expansions_dir is None:
            self._log(
                ContentScope.SERIES,
                "No expansion data for %s",
                series.label,
            )
            return

        entries = self.loader.load_expansions(series)
        if not entries:
            self._report_empty(
                ContentScope.SERIES, series.id, "no expansions", report
            )
            return

        for entry in entries:
            shell, raw_sets = self._split_expansion(entry, report)
            if shell is None:
                continue

            expansion = self._parse(RawExpansion, shell, report)
            if expansion is None:
                continue

            await self._write_expansion(expansion, series.id, report)

            if not raw_sets:
                self._report_empty(
                    ContentScope.EXPANSION, expansion.id, "no sets", report
                )
                continue

            for index, raw_set in enumerate(raw_sets):
                set_entry = Entry(data=raw_set, origin=entry.origin, index=index)
                await self._sync_set(series, expansion.id, set_entry, report)

    async def _sync_set(
        self,
        series:       RawSeries,
        expansion_id: str,
        entry:        Entry,
        report:       SyncReport,
    ) -> None:
        """
        Sync one set and every card beneath it.

        Parameters
        ----------
        series : `RawSeries`
            The parsed parent series, used to locate the cards file.
        expansion_id : `str`
            The ID of the parent expansion.
        entry : `Entry`
            The raw set entry.
        report : `SyncReport`
            The report being built.
        """
        set_ = self._parse(RawSet, entry, report)
        if set_ is None:
            return

        if not set_.is_drawable:
            self._report_empty(
                ContentScope.SET, set_.id, "no rarity table", report
            )

        cards = self._collect_cards(series, set_, report)

        await self._write_set(set_, expansion_id, report)

        for card in cards:
            await self._write_card(card, set_.id, report)
            await self._write_prints(card, report)

    def _collect_cards(
        self,
        series: RawSeries,
        set_:   RawSet,
        report: SyncReport,
    ) -> list[RawCard]:
        """
        Parse every card in a set, dropping the ones that fail.

        A set with a null `cards_file` has no card data authored yet.
        Its own row is still written, so there is nothing to read and
        nothing worth warning about.

        A card whose rarity isn't in its set's table is dropped on its
        own. v1 abandoned the entire set on the first such card, so a
        single typo could cost a few hundred rows.

        Parameters
        ----------
        series : `RawSeries`
            The parsed parent series.
        set_ : `RawSet`
            The parsed parent set.
        report : `SyncReport`
            The report being built.

        Returns
        -------
        `list[RawCard]`
            The cards that parsed and passed their rarity check.
        """
        if set_.cards_file is None:
            self._log(
                ContentScope.SET,
                "No card data for %s",
                set_.label,
            )
            return []

        entries = self.loader.load_cards(series, set_)
        if not entries:
            self._report_empty(ContentScope.SET, set_.id, "no cards", report)
            return []

        defined = set_.defined_rarities
        cards: list[RawCard] = []

        for entry in entries:
            card = self._parse(RawCard, entry, report)
            if card is None:
                continue

            if card.rarity not in defined:
                self._handle(
                    UndefinedCardRarityError(
                        card.id, set_.id, card.rarity, defined, entry.origin
                    ),
                    report,
                )
                continue

            cards.append(card)

        return cards

    # ── Parsing ───────────────────────────────────────────────────────────────

    def _split_expansion(
        self,
        entry:  Entry,
        report: SyncReport,
    ) -> tuple[Entry | None, list[Any]]:
        """
        Split an expansion entry into its own fields and its raw set
        entries, so a malformed set doesn't fail its expansion.

        Parameters
        ----------
        entry : `Entry`
            The raw expansion entry.
        report : `SyncReport`
            The report being built.

        Returns
        -------
        `tuple[Entry | None, list[Any]]`
            The shell entry and the raw set entries, or `(None, [])`
            if `sets` was the wrong shape entirely.
        """
        try:
            shell, raw_sets = RawExpansion.split(entry.data)
        except ValueError as e:
            self._handle(
                EntityValidationError(
                    ContentScope.EXPANSION, entry.id, e, entry.origin
                ),
                report,
            )
            return None, []

        return Entry(data=shell, origin=entry.origin, index=entry.index), raw_sets

    def _parse[M: ContentEntity](
        self,
        model_cls: type[M],
        entry:     Entry,
        report:    SyncReport,
    ) -> M | None:
        """
        Validate one entry into a model and claim its ID.

        Replaces v1's `_validate_or_skip`, which took the scope and a
        free-text `kind` label as separate arguments alongside an
        optional `seen` set, and swallowed a `ValidationError` while
        letting the `ValueError` from its own duplicate check escape.

        Parameters
        ----------
        model_cls : `type[M]`
            The model to validate into. Its `SCOPE` supplies the scope.
        entry : `Entry`
            The raw entry.
        report : `SyncReport`
            The report being built.

        Returns
        -------
        `M` | `None`
            The validated model, or None if it should be skipped.

        Raises
        ------
        `EntityError`
            If the scope is strict, or `max_failures` is reached.
        """
        scope = model_cls.SCOPE

        try:
            model = model_cls.model_validate(entry.data)
        except ValidationError as e:
            self._handle(
                EntityValidationError(scope, entry.id, e, entry.origin), report
            )
            return None

        try:
            self._registry.claim(scope, model.id, entry.origin)
        except DuplicateEntityError as e:
            self._handle(e, report)
            return None

        if model.unknown_fields:
            message = (
                f"{scope.label} {model.id!r} has unrecognised key(s) "
                f"{list(model.unknown_fields)} in {entry.origin} — "
                f"they will not be synced"
            )
            report.warn(message)
            LOG.warning("%s", message)

        return model

    # ── Policy ────────────────────────────────────────────────────────────────

    def _handle(self, error: EntityError, report: SyncReport) -> None:
        """
        Apply the configured failure policy to one failure.

        A strict scope re-raises immediately. Anything else is
        recorded and the sync moves on — unless `max_failures` has
        been reached, which ends the run.

        Parameters
        ----------
        error : `EntityError`
            The failure, which carries its own scope and location.
        report : `SyncReport`
            The report being built.

        Raises
        ------
        `EntityError`
            If the failure's scope is listed in `failure_scopes`.
        `ContentSyncError`
            If `max_failures` has been reached.
        """
        if self.config.is_strict(error.scope):
            LOG.error("[%s] %s", error.scope.name, error)
            raise error

        report.failed(error)
        LOG.warning("[%s] Skipping — %s", error.scope.name, error)

        limit = self.config.max_failures
        if limit is not None and report.failure_count >= limit:
            raise ContentSyncError(report.failures)

    def _report_empty(
        self,
        scope:     ContentScope,
        entity_id: str,
        what:      str,
        report:    SyncReport,
    ) -> None:
        """
        Note a container that turned out to be empty.

        A warning by default, a failure when `strict_empty` is set.
        Either way it is always logged — v1 routed these through the
        scope-gated logger, so an entire series with no expansions
        could pass unmentioned.

        Parameters
        ----------
        scope : `ContentScope`
            The empty container's scope.
        entity_id : `str`
            The empty container's ID.
        what : `str`
            What was missing, e.g. "no cards".
        report : `SyncReport`
            The report being built.

        Raises
        ------
        `EntityError`
            If `strict_empty` is set and the scope is strict.
        """
        message = f"{scope.label} {entity_id!r} has {what}"

        if self.config.strict_empty:
            self._handle(
                EntityValidationError(scope, entity_id, ValueError(what)), report
            )
            return

        report.warn(message)
        LOG.warning("[%s] %s", scope.name, message)

    # ── Writes ────────────────────────────────────────────────────────────────

    async def _write_series(self, series: RawSeries, report: SyncReport) -> None:
        """
        Insert or update one series row.

        The era column is derived from the series' release date, since
        the source files don't carry one.

        Parameters
        ----------
        series : `RawSeries`
            The parsed series.
        report : `SyncReport`
            The report being built.
        """
        self._log(ContentScope.SERIES, "Syncing %s", series.label)

        era    = SeriesEra.from_release_date(series.release_date)
        values = series.to_row(exclude={"id", "expansions_dir"}, era=era)

        if self._existing.has(ContentScope.SERIES, series.id):
            await self._series_repo.update(series.id, **values)
            report.updated(ContentScope.SERIES)
        else:
            await self._series_repo.create(id=series.id, **values)
            self._existing.record(ContentScope.SERIES, series.id)
            report.created(ContentScope.SERIES)

    async def _write_expansion(
        self,
        expansion: RawExpansion,
        series_id: str,
        report:    SyncReport,
    ) -> None:
        """
        Insert or update one expansion row.

        Parameters
        ----------
        expansion : `RawExpansion`
            The parsed expansion.
        series_id : `str`
            The ID of the parent series.
        report : `SyncReport`
            The report being built.
        """
        self._log(ContentScope.EXPANSION, "Syncing %s", expansion.label)

        values = expansion.to_row(
            exclude={"id", "sets"},
            series_id=series_id,
        )

        if self._existing.has(ContentScope.EXPANSION, expansion.id):
            await self._expansion_repo.update(expansion.id, **values)
            report.updated(ContentScope.EXPANSION)
        else:
            await self._expansion_repo.create(id=expansion.id, **values)
            self._existing.record(ContentScope.EXPANSION, expansion.id)
            report.created(ContentScope.EXPANSION)

    async def _write_set(
        self,
        set_:         RawSet,
        expansion_id: str,
        report:       SyncReport,
    ) -> None:
        """
        Insert or update one set row, along with its rarity table.

        `printed_total` is stringified because the column is a
        `String` while the model holds an `int`.

        Parameters
        ----------
        set_ : `RawSet`
            The parsed set.
        expansion_id : `str`
            The ID of the parent expansion.
        report : `SyncReport`
            The report being built.
        """
        self._log(ContentScope.SET, "Syncing %s", set_.label)

        values = set_.to_row(
            exclude={"id", "cards_file", "rarities"},
            expansion_id=expansion_id,
            printed_total=str(set_.printed_total),
        )

        if self._existing.has(ContentScope.SET, set_.id):
            await self._set_repo.update(set_.id, rarities=set_.rarities, **values)
            report.updated(ContentScope.SET)
        else:
            await self._set_repo.create(
                id=set_.id, rarities=set_.rarities, **values
            )
            self._existing.record(ContentScope.SET, set_.id)
            report.created(ContentScope.SET)

    async def _write_card(
        self,
        card:   RawCard,
        set_id: str,
        report: SyncReport,
    ) -> None:
        """
        Insert or update one card row, along with its Pokédex numbers.

        Parameters
        ----------
        card : `RawCard`
            The parsed card.
        set_id : `str`
            The ID of the parent set.
        report : `SyncReport`
            The report being built.
        """
        self._log(ContentScope.CARD, "Syncing %s", card.label)

        values = card.to_row(
            exclude={"id", "prints", "pokedex"},
            set_id=set_id,
            number=card.number,
        )

        if self._existing.has(ContentScope.CARD, card.id):
            await self._card_repo.update(card.id, pokedex=card.pokedex, **values)
            report.updated(ContentScope.CARD)
        else:
            await self._card_repo.create(
                id=card.id, pokedex=card.pokedex, **values
            )
            self._existing.record(ContentScope.CARD, card.id)
            report.created(ContentScope.CARD)

    # ── Prints ────────────────────────────────────────────────────────────────

    async def _write_prints(self, card: RawCard, report: SyncReport) -> None:
        """
        Resolve print IDs and write every print for one card.

        The primary print always takes the card's own ID, with no
        suffix. Every other print is matched against the existing rows
        by variant, so reordering variants in YAML never orphans a
        previously synced row; only genuinely new variants are given a
        fresh `_N` suffix, skipping any already in use.

        Parameters
        ----------
        card : `RawCard`
            The parsed card, whose prints are written.
        report : `SyncReport`
            The report being built.
        """
        # setdefault, not get — `_write_print` records new prints into this
        # same dict as it goes, so both must be the one stored in the
        # snapshot rather than a throwaway copy for a card with no prints yet.
        known = self._existing.prints.setdefault(card.id, {})
        used = {
            index
            for print_id in known.values()
            if (index := self._suffix_of(print_id)) is not None
        }

        self._log(
            ContentScope.PRINT, "Syncing %d print(s) for %s", len(card.prints), card.id
        )

        next_index = 1
        for print_ in card.prints:
            if print_.is_primary:
                print_id = card.id
            elif print_.variant in known:
                print_id = known[print_.variant]
            else:
                while next_index in used:
                    next_index += 1
                print_id = f"{card.id}_{next_index}"
                used.add(next_index)
                next_index += 1

            await self._write_print(card.id, print_id, print_, report)

    async def _write_print(
        self,
        card_id:  str,
        print_id: str,
        print_:   RawPrint,
        report:   SyncReport,
    ) -> None:
        """
        Insert or update one print row.

        Parameters
        ----------
        card_id : `str`
            The ID of the parent card.
        print_id : `str`
            The resolved ID for this print.
        print_ : `RawPrint`
            The parsed print.
        report : `SyncReport`
            The report being built.
        """
        self._log(ContentScope.PRINT, "Syncing print %s (%s)", print_id, print_.label)

        values = print_.to_row()
        known  = self._existing.prints.setdefault(card_id, {})

        if print_.variant in known:
            await self._print_repo.update(print_id, card_id=card_id, **values)
            report.updated(ContentScope.PRINT)
        else:
            await self._print_repo.create(
                id=print_id, card_id=card_id, **values
            )
            known[print_.variant] = print_id
            report.created(ContentScope.PRINT)

    @staticmethod
    def _suffix_of(print_id: str) -> int | None:
        """
        Extract the numeric suffix from a print ID.

        Parameters
        ----------
        print_id : `str`
            The print ID, e.g. `base1-2_3`.

        Returns
        -------
        `int` | `None`
            The suffix, or None if the ID has no numeric one.
        """
        _, separator, suffix = print_id.rpartition("_")
        return int(suffix) if separator and suffix.isdigit() else None

    # ── Logging ───────────────────────────────────────────────────────────────

    def _log(self, scope: ContentScope, msg: str, *args: object) -> None:
        """
        Emit a per-entity progress message, gated by `log_scopes`.

        Only progress chatter passes through here. Warnings and
        failures are logged directly, at their own level, regardless
        of which scopes are configured — v1 gated those too, so
        turning off `log_scopes` for a scope also silenced its
        problems.

        Parameters
        ----------
        scope : `ContentScope`
            The scope this message belongs to.
        msg : `str`
            The message, with %-style placeholders.
        *args
            Arguments for the placeholders.
        """
        if not self.config.is_logged(scope):
            return
        LOG.debug("[%s] " + msg, scope.name, *args)
