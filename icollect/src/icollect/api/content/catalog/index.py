from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from types import MappingProxyType
import unicodedata

if TYPE_CHECKING:
    from typing import Callable, Iterable, Mapping


__all__ = (
    "Index",
    "SearchIndex",
    "normalise",
)


# ── Text ──────────────────────────────────────────────────────────────────────

def normalise(text: str, /) -> str:
    """
    Fold text to a form suitable for matching user input.

    Lowercases and strips accents, so a search for "pokemon" matches
    "Pokémon" and "farfetchd" matches "Farfetch'd" once punctuation is
    dropped by the caller. Applied once per name at build time and once
    per query at search time — never per comparison.

    Parameters
    ----------
    text : `str`
        The text to fold.

    Returns
    -------
    `str`
        The folded text.
    """
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


# ── Grouping ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Index[K, V]:
    """
    An immutable one-to-many index built once and read forever.

    The point of the cache is that questions asked constantly should not
    be answered by a scan. v1 answered "every card at this rarity" by
    filtering all ~20k cards on every call, from a method duplicated on
    four container classes. Here the grouping is computed once at build
    time and every lookup is a dict hit.

    A missing key yields an empty tuple rather than raising, because
    "no cards at that rarity" is a normal answer, not an error.

    Attributes
    ----------
    groups : `Mapping[K, tuple[V, ...]]`
        The grouped values, read-only.
    """

    groups: Mapping[K, tuple[V, ...]]

    @classmethod
    def build(
        cls,
        values: Iterable[V],
        key:    Callable[[V], K],
    ) -> Index[K, V]:
        """
        Group values by a single key each.

        Parameters
        ----------
        values : `Iterable[V]`
            The values to index.
        key : `Callable[[V], K]`
            Extracts one key per value.

        Returns
        -------
        `Index[K, V]`
            The built index.
        """
        buckets: dict[K, list[V]] = {}
        for value in values:
            buckets.setdefault(key(value), []).append(value)
        return cls(_freeze(buckets))

    @classmethod
    def build_multi(
        cls,
        values: Iterable[V],
        keys:   Callable[[V], Iterable[K]],
    ) -> Index[K, V]:
        """
        Group values by several keys each.

        For the genuinely many-to-many dimensions: a dual-type card is
        indexed under both energies, a TAG TEAM card under every Pokedex
        number it features.

        Parameters
        ----------
        values : `Iterable[V]`
            The values to index.
        keys : `Callable[[V], Iterable[K]]`
            Extracts every key a value belongs under.

        Returns
        -------
        `Index[K, V]`
            The built index.
        """
        buckets: dict[K, list[V]] = {}
        for value in values:
            for key in keys(value):
                buckets.setdefault(key, []).append(value)
        return cls(_freeze(buckets))

    def __getitem__(self, key: K, /) -> tuple[V, ...]:
        """Return the values under `key`, or an empty tuple."""
        return self.groups.get(key, ())

    def get(self, key: K, /) -> tuple[V, ...]:
        """Return the values under `key`, or an empty tuple."""
        return self.groups.get(key, ())

    def __contains__(self, key: object, /) -> bool:
        return key in self.groups

    def __len__(self) -> int:
        """Number of distinct keys."""
        return len(self.groups)

    @property
    def keys(self) -> frozenset[K]:
        """Every key present in this index."""
        return frozenset(self.groups)

    @property
    def total(self) -> int:
        """Total number of indexed entries, counting duplicates once per key."""
        return sum(len(bucket) for bucket in self.groups.values())


def _freeze[K, V](buckets: dict[K, list[V]]) -> Mapping[K, tuple[V, ...]]:
    """Convert mutable buckets into a read-only mapping of tuples."""
    return MappingProxyType({k: tuple(v) for k, v in buckets.items()})


# ── Search ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class SearchIndex[V]:
    """
    An immutable name-search index over one kind of cached object.

    v1 kept a `(name_lower, card)` list for cards only and rebuilt the
    equivalent inline — with a fresh `.lower()` per candidate per call —
    for series, expansions and sets. Here every searchable level gets the
    same prepared index, names are folded once at build time, and results
    are ranked so an exact match never sorts below an incidental
    substring.

    Ranking is exact match, then prefix, then substring; ties keep
    catalog order.

    Attributes
    ----------
    entries : `tuple[tuple[str, V], ...]`
        (folded name, value) pairs in catalog order.
    """

    entries: tuple[tuple[str, V], ...]

    @classmethod
    def build(
        cls,
        values: Iterable[V],
        name:   Callable[[V], str],
    ) -> SearchIndex[V]:
        """
        Fold every value's name once and store it alongside the value.

        Parameters
        ----------
        values : `Iterable[V]`
            The values to index.
        name : `Callable[[V], str]`
            Extracts the searchable name from a value.

        Returns
        -------
        `SearchIndex[V]`
            The built index.
        """
        return cls(tuple((normalise(name(v)), v) for v in values))

    def search(self, query: str, /, *, limit: int = 25) -> tuple[V, ...]:
        """
        Return values whose name matches the query, best match first.

        Parameters
        ----------
        query : `str`
            The text to match. Folded the same way the names were, so
            case and accents are ignored.
        limit : `int`
            Maximum number of results. Defaults to 25 to match Discord's
            select-menu option limit. A blank query is answered with the
            alphabetically first `limit` values, so an autocomplete has
            options before the first keystroke.

        Returns
        -------
        `tuple[V, ...]`
            Matching values, ranked exact then prefix then substring, up
            to `limit`. A blank query returns the first `limit` values
            alphabetically.
        """
        folded = normalise(query).strip()
        if not folded:
            ordered = sorted(self.entries, key=lambda entry: entry[0])
            return tuple(value for _, value in ordered[:limit])

        exact:     list[V] = []
        prefixed:  list[V] = []
        contained: list[V] = []

        for name, value in self.entries:
            if name == folded:
                exact.append(value)
            elif name.startswith(folded):
                prefixed.append(value)
            elif folded in name:
                contained.append(value)

        return tuple((exact + prefixed + contained)[:limit])

    def __len__(self) -> int:
        """Number of indexed values."""
        return len(self.entries)
