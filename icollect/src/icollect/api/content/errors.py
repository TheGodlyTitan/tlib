"""
Errors
~~~~~~
Two roots, both under `iCollectException`. `ContentError` carries
every failure of the pipeline: the sync raises its source and entity
branches, the catalog raises `CatalogBuildError`.
`ContentNotFoundError` carries the lookups, which are misses rather
than failures and so inherit no `ValueError`.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

from errors import iCollectException
from lib.enums import ContentScope

if TYPE_CHECKING:
    from collections.abc import Iterable

    from lib.enums import CardRarity


__all__ = (
    # Base
    "ContentError",
    # Configuration
    "ContentConfigError",
    # Source
    "ContentSourceError",
    "SourceNotFoundError",
    "MalformedSourceError",
    "InvalidSourceShapeError",
    "UnsafeSourcePathError",
    # Entity
    "EntityError",
    "EntityValidationError",
    "DuplicateEntityError",
    "UndefinedCardRarityError",
    # Aggregate
    "ContentSyncError",
    # Catalog
    "CatalogBuildError",
    "CatalogIntegrityError",
    # Lookup
    "ContentNotFoundError",
    "CategoryNotFoundError",
    "SeriesNotFoundError",
    "ExpansionNotFoundError",
    "CardNotFoundError",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class ContentError(iCollectException, ValueError):
    """
    Base class for every error raised by the content pipeline.

    Rooted at `iCollectException` so content failures are caught by the
    application-wide handler alongside config and database errors.

    Also inherits `ValueError` so that subclasses raised from inside a
    Pydantic field or model validator are wrapped into a
    `ValidationError` rather than escaping the validation machinery.
    The catalog errors below inherit it by joining the tree, which
    nothing catches around a build.
    """


# ── Configuration ─────────────────────────────────────────────────────────────

class ContentConfigError(ContentError):
    """
    Raised when the content config is internally inconsistent: a
    problem with the settings themselves, not with the data they
    point at.
    """


# ── Source ────────────────────────────────────────────────────────────────────

class ContentSourceError(ContentError):
    """
    Base class for failures reading the YAML source tree.

    Every source error names the file it concerns, so a failure can
    always be traced back to a path on disk.

    Attributes
    ----------
    path : `Path`
        The file or directory the failure concerns.
    """

    def __init__(self, path: Path, message: str) -> None:
        self.path = path
        super().__init__(message)


class SourceNotFoundError(ContentSourceError):
    """
    Raised when an expected source file or directory is missing.

    Attributes
    ----------
    path : `Path`
        The path that doesn't exist.
    expected : `str`
        What was expected there — e.g. "series file", "content root".
    """

    def __init__(self, path: Path, expected: str = "source file") -> None:
        self.expected = expected
        super().__init__(path, f"Missing {expected}: {path}")


class MalformedSourceError(ContentSourceError):
    """
    Raised when a source file exists but isn't parseable as YAML.

    Attributes
    ----------
    path : `Path`
        The unparseable file.
    error : `Exception`
        The underlying parser error.
    """

    def __init__(self, path: Path, error: Exception) -> None:
        self.error = error
        super().__init__(path, f"Malformed YAML in {path}: {error}")


class InvalidSourceShapeError(ContentSourceError):
    """
    Raised when a source file parses but holds the wrong structure —
    e.g. a mapping where a list of entries was expected.

    Attributes
    ----------
    path : `Path`
        The file with the unexpected shape.
    expected : `str`
        The structure that was expected.
    found : `str`
        The type name actually found.
    """

    def __init__(self, path: Path, expected: str, found: str) -> None:
        self.expected = expected
        self.found = found
        super().__init__(path, f"{path} must contain {expected}, got {found}")


class UnsafeSourcePathError(ContentSourceError):
    """
    Raised when a path read out of the YAML data would escape the
    content root — an absolute path, or one that climbs out with
    `..`.

    Data files name their own children (`expansions_dir`,
    `cards_file`), so those values are resolved against the content
    root and rejected if they point outside it.

    Attributes
    ----------
    path : `Path`
        The content root the value tried to escape.
    value : `str`
        The offending path value from the YAML.
    """

    def __init__(self, path: Path, value: str) -> None:
        self.value = value
        super().__init__(
            path,
            f"Unsafe content path {value!r} — must stay inside {path}",
        )


# ── Entity ────────────────────────────────────────────────────────────────────

class EntityError(ContentError):
    """
    Base class for failures attributable to one entry in the content
    tree.

    Every entity error carries the same three facts, so the manager
    can apply failure policy, log, and report on any of them without
    special-casing: which scope failed, which ID, and where it came
    from.

    Attributes
    ----------
    scope : `ContentScope`
        Which level of the tree the failure belongs to.
    entity_id : `str` | `None`
        The ID of the offending entry, or None when it couldn't be
        determined (e.g. the `id` field itself was missing).
    origin : `Path` | `None`
        The source file the entry was read from, if known.
    """

    def __init__(
        self,
        scope:     ContentScope,
        entity_id: str | None,
        message:   str,
        origin:    Path | None = None,
    ) -> None:
        self.scope     = scope
        self.entity_id = entity_id
        self.origin    = origin
        super().__init__(message)

    @property
    def location(self) -> str:
        """
        A short human-readable pointer to the offending entry.

        Returns
        -------
        `str`
            The scope label and ID, suffixed with the source file when
            one is known.
        """
        target = (
            f"{self.scope.label} {self.entity_id!r}"
            if self.entity_id
            else self.scope.label
        )
        return f"{target} ({self.origin})" if self.origin else target


class EntityValidationError(EntityError):
    """
    Raised when an entry fails model validation.

    Replaces v1's `EntityContentError`, which built its message from
    the raw underlying exception and had no idea which file the entry
    came from.

    Attributes
    ----------
    error : `Exception`
        The underlying validation error.
    """

    def __init__(
        self,
        scope:     ContentScope,
        entity_id: str | None,
        error:     Exception,
        origin:    Path | None = None,
    ) -> None:
        self.error = error
        super().__init__(
            scope,
            entity_id,
            f"{scope.label} {entity_id!r} failed validation: {error}",
            origin,
        )


class DuplicateEntityError(EntityError):
    """
    Raised when an ID appears more than once anywhere in the tree —
    two series sharing an ID, or the same card listed in two
    different files.

    Attributes
    ----------
    first_seen : `Path` | `None`
        The source file the ID was first claimed by, when known.
    """

    def __init__(
        self,
        scope:      ContentScope,
        entity_id:  str,
        origin:     Path | None = None,
        first_seen: Path | None = None,
    ) -> None:
        self.first_seen = first_seen

        message = f"Duplicate {scope.value} ID: {entity_id!r}"
        if first_seen is not None:
            message = f"{message} — already defined in {first_seen}"

        super().__init__(scope, entity_id, message, origin)


class UndefinedCardRarityError(EntityError):
    """
    Raised when a card's rarity isn't listed in its parent set's
    rarity table.

    Unlike v1, which raised on the first offending card and abandoned
    the whole set, this is raised once per card so a single bad rarity
    doesn't hide the others beside it.

    Attributes
    ----------
    card_id : `str`
        The ID of the card with the undefined rarity.
    set_id : `str`
        The ID of the parent set.
    rarity : `CardRarity`
        The card's rarity, absent from the set's table.
    defined : `frozenset[CardRarity]`
        The rarities the set actually defines.
    """

    def __init__(
        self,
        card_id: str,
        set_id:  str,
        rarity:  CardRarity,
        defined: Iterable[CardRarity],
        origin:  Path | None = None,
    ) -> None:
        self.card_id = card_id
        self.set_id  = set_id
        self.rarity  = rarity
        self.defined = frozenset(defined)

        known = sorted(r.value for r in self.defined) or ["<none>"]
        super().__init__(
            ContentScope.CARD,
            card_id,
            f"Card {card_id!r} has rarity {rarity.value!r}, which isn't "
            f"defined in set {set_id!r}'s rarity table (defined: {known})",
            origin,
        )


# ── Aggregate ─────────────────────────────────────────────────────────────────

class ContentSyncError(ContentError):
    """
    Raised at the end of a sync that collected one or more failures in
    a non-strict scope.

    v1 had no equivalent — a skipped entity was logged and forgotten,
    so a sync that silently dropped half the catalogue still reported
    success. This surfaces the tally and the first few causes, while
    the full list stays on the report.

    Attributes
    ----------
    failures : `tuple[EntityError, ...]`
        Every failure collected during the sync, in the order hit.
    """

    PREVIEW = 5

    def __init__(self, failures: Iterable[EntityError]) -> None:
        self.failures = tuple(failures)

        preview = "\n".join(f"  - {f}" for f in self.failures[: self.PREVIEW])
        remaining = len(self.failures) - self.PREVIEW
        if remaining > 0:
            preview = f"{preview}\n  ... and {remaining} more"

        super().__init__(
            f"Content sync finished with {len(self.failures)} "
            f"failure(s):\n{preview}"
        )


# ── Catalog ───────────────────────────────────────────────────────────────────

class CatalogBuildError(ContentError):
    """
    Base class for every error raised while building the catalog.
    """


class CatalogIntegrityError(CatalogBuildError):
    """
    Raised when the catalog read out of the database cannot form a
    coherent object graph.

    The catalog is built once at startup and then trusted for the whole
    process lifetime, so a broken graph is worth failing loudly for
    rather than discovering as an AttributeError in a command handler
    hours later. Every problem found in one pass is reported together:
    a catalog with one orphaned card usually has several.

    Attributes
    ----------
    problems : `tuple[str, ...]`
        One human-readable line per problem found.
    """

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        listed = "\n".join(f"  - {problem}" for problem in problems)
        super().__init__(
            f"Catalog failed {len(problems)} integrity check(s):\n{listed}"
        )


# ── Lookup ────────────────────────────────────────────────────────────────────

class ContentNotFoundError(iCollectException):
    """
    Base for a lookup that found no matching catalog entity.

    Attributes
    ----------
    entity_id : `str`
        The ID that was looked up.
    in_database : `bool`
        Whether the entity exists in the database despite missing from
        the catalog. True means the catalog needs a rebuild, not that
        the user mistyped.
    label : `str`
        Human-readable name of the entity type, per subclass.
    """

    label: str = "Item"

    def __init__(
        self,
        entity_id:   str,
        message:     str,
        *,
        in_database: bool = False,
    ) -> None:
        self.entity_id   = entity_id
        self.in_database = in_database
        super().__init__(message)


class CategoryNotFoundError(ContentNotFoundError):
    """Raised when the catalog holds no series for a category."""
    label = "Category"

    def __init__(self, category: str, *, in_database: bool = False) -> None:
        super().__init__(
            category,
            f"Category not found (category={category})",
            in_database = in_database,
        )


class SeriesNotFoundError(ContentNotFoundError):
    """Raised when a series lookup finds no matching series."""
    label = "Series"

    def __init__(self, series_id: str, *, in_database: bool = False) -> None:
        super().__init__(
            series_id,
            f"Series not found (series_id={series_id})",
            in_database = in_database,
        )


class ExpansionNotFoundError(ContentNotFoundError):
    """Raised when an expansion lookup finds no matching expansion."""
    label = "Expansion"

    def __init__(self, expansion_id: str, *, in_database: bool = False) -> None:
        super().__init__(
            expansion_id,
            f"Expansion not found (expansion_id={expansion_id})",
            in_database = in_database,
        )


class CardNotFoundError(ContentNotFoundError):
    """Raised when a card lookup finds no matching card."""
    label = "Card"

    def __init__(self, card_id: str, *, in_database: bool = False) -> None:
        super().__init__(
            card_id,
            f"Card not found (card_id={card_id})",
            in_database = in_database,
        )
