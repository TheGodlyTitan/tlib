from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import dataclass
from pathlib import Path
import yaml

from ..errors import (
    InvalidSourceShapeError,
    UnsafeSourcePathError,
    MalformedSourceError,
    SourceNotFoundError,
)

if TYPE_CHECKING:
    from .models import (
        RawSeries,
        RawSet,
    )


__all__ = (
    "Entry",
    "ContentLoader",
)


SERIES_FILE    = "series.yml"
EXPANSION_FILE = "expansions.yml"
CARDS_DIR      = "cards"


@dataclass(frozen=True, slots=True)
class Entry:
    """
    One raw mapping read out of a source file, tagged with where it
    came from.

    v1 passed bare dicts around, so a validation failure could name
    the entity but never the file or position it was read from —
    with 4,900 cards spread across 53 files, that is the difference
    between a fixable error and a search.

    Attributes
    ----------
    data : `dict[str, Any]`
        The raw mapping.
    origin : `Path`
        The file the entry was read from.
    index : `int`
        The entry's zero-based position within that file.
    """

    data:   dict[str, Any]
    origin: Path
    index:  int

    @property
    def id(self) -> str | None:
        """
        The entry's declared ID, if it has a usable one.

        Read defensively — this is used to label failures, including
        failures caused by the entry being the wrong shape entirely.

        Returns
        -------
        `str` | `None`
            The `id` value if it's a non-blank string, else None.
        """
        value = self.data.get("id")
        return value.strip() if isinstance(value, str) and value.strip() else None

    @property
    def where(self) -> str:
        """
        A human-readable pointer to this entry's position.

        Returns
        -------
        `str`
            The file and entry index, e.g. "cards/1_base_set.yml#12".
        """
        return f"{self.origin}#{self.index}"


class ContentLoader:
    """
    Reads the YAML source tree and hands back raw entries.

    Every filesystem and parsing concern lives here, so the manager
    deals only in entries and models. Three things change from v1,
    where this logic was four private methods on the manager:

    - Missing files, unparseable YAML, and wrong-shaped documents all
      raise typed `ContentSourceError`s. v1 let `FileNotFoundError`
      and `yaml.YAMLError` escape as-is, past the `except ContentError`
      in the startup path, killing the process.
    - Paths named by the data (`expansions_dir`, `cards_file`) are
      resolved and confirmed to stay inside the content root.
    - Entries carry their origin, so failures can cite a file.

    Attributes
    ----------
    root : `Path`
        The content root every source path is resolved against.
    """

    def __init__(self, root: Path) -> None:
        self.root = root

    # ── Resolution ────────────────────────────────────────────────────────────

    def verify_root(self) -> None:
        """
        Confirm the content root exists and is a directory.

        Called once at the start of a sync so a mistyped `source`
        fails immediately, with a message naming the path, rather
        than as a `FileNotFoundError` on the first read.

        Raises
        ------
        `SourceNotFoundError`
            If the root is missing or isn't a directory.
        """
        if not self.root.is_dir():
            raise SourceNotFoundError(self.root, "content root directory")

    def _resolve(self, *parts: str) -> Path:
        """
        Join data-supplied path segments onto the content root and
        confirm the result stays inside it.

        The models already reject absolute paths and `..` segments,
        so this is the second of two checks — it also catches a
        symlink pointing out of the tree, which no amount of string
        validation can.

        Parameters
        ----------
        *parts
            Path segments, relative to the content root.

        Returns
        -------
        `Path`
            The resolved path.

        Raises
        ------
        `UnsafeSourcePathError`
            If the resolved path falls outside the content root.
        """
        candidate = self.root.joinpath(*parts)

        try:
            resolved = candidate.resolve()
            root     = self.root.resolve()
        except OSError:
            return candidate

        if resolved != root and root not in resolved.parents:
            raise UnsafeSourcePathError(self.root, "/".join(parts))

        return candidate

    # ── Reading ───────────────────────────────────────────────────────────────

    def _read_entries(self, path: Path, scope_label: str) -> list[Entry]:
        """
        Read a YAML file expected to hold a list of mappings.

        A null or empty document is an empty list. Anything else that
        isn't a list of mappings is a source error naming the file.

        Parameters
        ----------
        path : `Path`
            The file to read.
        scope_label : `str`
            What the file should contain, for error messages.

        Returns
        -------
        `list[Entry]`
            The entries, tagged with their origin and position.

        Raises
        ------
        `SourceNotFoundError`
            If the file doesn't exist.
        `MalformedSourceError`
            If the file isn't parseable as YAML, or can't be read.
        `InvalidSourceShapeError`
            If the document isn't a list of mappings.
        """
        if not path.is_file():
            raise SourceNotFoundError(path, f"{scope_label} file")

        try:
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise MalformedSourceError(path, e) from e
        except OSError as e:
            raise MalformedSourceError(path, e) from e

        if document is None:
            return []

        if not isinstance(document, list):
            raise InvalidSourceShapeError(
                path,
                f"a list of {scope_label} entries",
                type(document).__name__,
            )

        entries: list[Entry] = []
        for index, item in enumerate(document):
            if not isinstance(item, dict):
                raise InvalidSourceShapeError(
                    path,
                    f"a list of {scope_label} mappings "
                    f"(entry {index} is not a mapping)",
                    type(item).__name__,
                )
            entries.append(Entry(data=item, origin=path, index=index))

        return entries

    # ── Sources ───────────────────────────────────────────────────────────────

    def load_series(self) -> list[Entry]:
        """
        Read the top-level series list.

        Returns
        -------
        `list[Entry]`
            The raw series entries.

        Raises
        ------
        `ContentSourceError`
            If `series.yml` is missing, unparseable, or malformed.
        """
        return self._read_entries(self._resolve(SERIES_FILE), "series")

    def load_expansions(self, series: RawSeries) -> list[Entry]:
        """
        Read a series' expansion list.

        Parameters
        ----------
        series : `RawSeries`
            The parsed series, whose `expansions_dir` names the
            directory to read from. It must not be null — the
            manager skips a series without expansion data before it
            gets here.

        Returns
        -------
        `list[Entry]`
            The raw expansion entries.

        Raises
        ------
        `ContentSourceError`
            If the directory or `expansions.yml` is missing,
            unparseable, or malformed.
        """
        directory = self._resolve(series.expansions_dir)
        if not directory.is_dir():
            raise SourceNotFoundError(
                directory, f"expansions directory for series {series.id!r}"
            )

        return self._read_entries(
            self._resolve(series.expansions_dir, EXPANSION_FILE),
            "expansion",
        )

    def load_cards(self, series: RawSeries, set_: RawSet) -> list[Entry]:
        """
        Read a set's card list.

        Parameters
        ----------
        series : `RawSeries`
            The parsed parent series, locating the cards directory.
        set_ : `RawSet`
            The parsed set, whose `cards_file` names the file.

        Returns
        -------
        `list[Entry]`
            The raw card entries.

        Raises
        ------
        `ContentSourceError`
            If the cards file is missing, unparseable, or malformed.
        """
        return self._read_entries(
            self._resolve(series.expansions_dir, CARDS_DIR, set_.cards_file),
            "card",
        )
