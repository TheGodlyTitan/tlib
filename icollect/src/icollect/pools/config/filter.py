from __future__ import annotations
from typing import TYPE_CHECKING
from enum import IntEnum, IntFlag

from pydantic import (
    field_validator,
    PrivateAttr,
    BaseModel,
    Field,
)
from utils.pydantic import allow_null_as_empty_list

from lib.types import (
    SeriesID,
    ExpansionID,
    SetID,
    CardID,
    PrintID,
)
from lib.enums import (
    CardRarity,
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    PrintFlags,
    coerce_enum
)

if TYPE_CHECKING:
    from typing import Any
    from api.content import (
        Expansion,
        Series,
        Print,
        Card,
        Set,
    )


__all__ = (
    "FilterScope",
    "PoolFilter",
)


# ── Scope ─────────────────────────────────────────────────────────────────────

class FilterScope(IntEnum):
    """
    The catalog level a filter field is decided at, ordered outermost
    first.

    Ordering is the point: a filter whose deepest populated field sits at
    `SET` is fully decided the moment the walk reaches a set, so its
    verdict applies to that set's whole subtree and never has to be
    re-asked per print. That is what lets `RateWalker` skip subtrees
    instead of descending to every print in the catalog and rejecting
    them one at a time, as v1 did.
    """

    SERIES    = 0
    EXPANSION = 1
    SET       = 2
    CARD      = 3
    PRINT     = 4


# Which fields are decided at which level. The single source of truth for
# `scope`, `is_empty` and the `admits_*` split below — a new filter field
# is added here and everything that reasons about levels picks it up.
_FIELDS_BY_SCOPE: dict[FilterScope, tuple[str, ...]] = {
    FilterScope.SERIES:    ("series_ids",),
    FilterScope.EXPANSION: ("expansion_ids",),
    FilterScope.SET:       ("set_ids",),
    FilterScope.CARD:      (
        "card_ids", "is_secret", "rarities", "artists",
        "pokedex", "supertypes", "subtypes", "energies",
    ),
    FilterScope.PRINT:     ("print_ids", "variants", "flags"),
}

_LIST_FIELDS = (
    "series_ids", "expansion_ids", "set_ids", "card_ids", "print_ids",
    "rarities", "artists", "pokedex", "supertypes", "variants",
)


class PoolFilter(BaseModel):
    """
    A single filter block — every populated field must match (AND across
    fields); each field's own list is OR'd internally (any listed value
    qualifies for that field).

    Used as both `PoolDefinition.include` (start empty, only matches get
    in) and `PoolDefinition.exclude` (start full, matches get removed) —
    polarity is decided by the caller, not by this class.

    Matching against the graph
    --------------------------
    `matches` takes a `Print` and reads its ancestors straight off
    it. v1 could not: cache v1's print knew only its own IDs, so the
    walker assembled a five-field `PrintContext` (print, card, set,
    expansion, series) at every leaf purely so the filter had something
    to read. Cache v2 wires those parents onto the print itself, which
    deletes the context object, its module, and the per-leaf allocation
    of one for every print in the catalog.

    Matching in levels
    ------------------
    The five `admits_*` methods each own exactly the fields decided at
    their level, and `matches` is their conjunction. The walker calls the
    same methods on the way down to prune whole subtrees, so pruning and
    matching cannot drift apart — there is only one implementation of
    each field's test.
    """

    # ── Identity filters ──────────────────────────────────────────────────────

    series_ids:    list[SeriesID]    = Field(default_factory=list)
    expansion_ids: list[ExpansionID] = Field(default_factory=list)
    set_ids:       list[SetID]       = Field(default_factory=list)
    card_ids:      list[CardID]      = Field(default_factory=list)
    print_ids:     list[PrintID]     = Field(default_factory=list)

    # ── Card attribute filters ────────────────────────────────────────────────

    is_secret:  bool | None         = None
    rarities:   list[CardRarity]    = Field(default_factory=list)
    artists:    list[str]           = Field(default_factory=list)
    pokedex:    list[int]           = Field(default_factory=list)
    supertypes: list[CardSupertype] = Field(default_factory=list)

    # ── Card bitmask filters ──────────────────────────────────────────────────

    subtypes: CardSubtypes = Field(default_factory=lambda: CardSubtypes(0))
    energies: CardEnergy   = Field(default_factory=lambda: CardEnergy(0))

    # ── Print attribute filters ───────────────────────────────────────────────

    variants: list[str]  = Field(default_factory=list)
    flags:    PrintFlags = Field(default_factory=lambda: PrintFlags(0))

    # ── Derived ───────────────────────────────────────────────────────────────
    #
    # Both are read once per node per level by the walker, and both cost a
    # pass over every field to compute. Settled at construction instead,
    # since a loaded config is never mutated.

    _scope: FilterScope = PrivateAttr(default=FilterScope.SERIES)
    _empty: bool        = PrivateAttr(default=True)

    def model_post_init(self, _context: Any, /) -> None:
        populated = [
            scope for scope, names in _FIELDS_BY_SCOPE.items()
            if any(self._is_populated(name) for name in names)
        ]
        self._empty = not populated
        self._scope = max(populated, default=FilterScope.SERIES)

    def _is_populated(self, name: str) -> bool:
        """
        True if `name` carries a value that constrains anything.

        `is_secret=False` counts — it restricts to non-secret cards. An
        empty list or a zero bitmask does not.
        """
        value = getattr(self, name)
        if value is None:
            return False
        if isinstance(value, bool):
            return True
        return bool(value)

    # ── Validators ────────────────────────────────────────────────────────────
    #
    # Every list field accepts a YAML null (a `rarities:` key with nothing
    # under it) and a bare scalar as well as a list. v1 accepted neither:
    # a null failed validation outright, and a scalar string was iterated
    # character by character, so `rarities: tcg_rare` tried to build a
    # rarity out of "t".

    @field_validator(*_LIST_FIELDS, mode="before")
    @classmethod
    def as_list(cls, value: object) -> list:
        """Accept a null or a bare scalar where a list is expected."""
        value = allow_null_as_empty_list(value)
        if isinstance(value, (list, tuple, set, frozenset)):
            return list(value)
        return [value]

    @field_validator("rarities", mode="after")
    @classmethod
    def as_rarities(cls, value: list[str | CardRarity]) -> list[CardRarity]:
        """Coerce rarity slugs into `CardRarity` members."""
        return [coerce_enum(CardRarity, item) for item in value]

    @field_validator("supertypes", mode="after")
    @classmethod
    def as_supertypes(cls, value: list[str | CardSupertype]) -> list[CardSupertype]:
        """Coerce supertype names into `CardSupertype` members."""
        return [
            item if isinstance(item, CardSupertype) else CardSupertype.parse(item)
            for item in value
        ]

    @field_validator("subtypes", mode="before")
    @classmethod
    def as_subtypes(cls, value: list[str] | CardSubtypes | None) -> CardSubtypes:
        """Fold a list of subtype names into a `CardSubtypes` bitmask."""
        if isinstance(value, CardSubtypes):
            return value
        return CardSubtypes.parse(allow_null_as_empty_list(value))

    @field_validator("energies", mode="before")
    @classmethod
    def as_energies(cls, value: list[str] | CardEnergy | None) -> CardEnergy:
        """Fold a list of energy names into a `CardEnergy` bitmask."""
        if isinstance(value, CardEnergy):
            return value
        return CardEnergy.parse(allow_null_as_empty_list(value))

    @field_validator("flags", mode="before")
    @classmethod
    def as_flags(cls, value: list[str] | PrintFlags | None) -> PrintFlags:
        """Fold a list of flag names into a `PrintFlags` bitmask."""
        if isinstance(value, PrintFlags):
            return value
        return PrintFlags.parse(allow_null_as_empty_list(value))

    # ── Introspection ─────────────────────────────────────────────────────────

    @property
    def scope(self) -> FilterScope:
        """
        The deepest level this filter populates a field at.

        Meaningless for an empty filter, which reports `SERIES`; callers
        check `is_empty` first. The walker never carries an empty filter:
        an empty `include` is rejected at config load, and an empty
        `exclude` is dropped before the walk begins.
        """
        return self._scope

    @property
    def is_empty(self) -> bool:
        """
        True if no field is populated.

        A property in v2, not the `is_empty()` method v1 exposed. It
        reports state and takes no arguments, like every neighbouring
        predicate on the catalog models (`is_subset`, `is_primary`).
        """
        return self._empty

    def settles_by(self, scope: FilterScope, /) -> bool:
        """
        True if every populated field is decided at `scope` or above.

        When this holds, a verdict reached at `scope` is final for that
        node's entire subtree — nothing deeper can change it.

        Parameters
        ----------
        scope : `FilterScope`
            The level the walk has reached.

        Returns
        -------
        `bool`
        """
        return self._scope <= scope

    def values_on(self, field: str, /) -> frozenset:
        """
        The values this filter offers on one field, as a set.

        Used by `PoolDefinition`'s overlap check to compare an include
        against an exclude field by field, whatever that field's shape —
        a list, a bitmask or a lone bool.

        Parameters
        ----------
        field : `str`
            A field name on this model.

        Returns
        -------
        `frozenset`
            The field's values — empty when it is not populated. A
            bitmask decomposes into its set bits.
        """
        if not self._is_populated(field):
            return frozenset()
        value = getattr(self, field)
        if isinstance(value, IntFlag):
            return frozenset(value)
        if isinstance(value, (list, tuple, set, frozenset)):
            return frozenset(value)
        return frozenset({value})

    # ── Matching ──────────────────────────────────────────────────────────────

    def matches(self, print: Print, /) -> bool:
        """
        True if every populated field matches `print`.

        AND across fields; OR within each field's list of values.

        Parameters
        ----------
        print : `Print`
            The print to test. Its ancestors are read off the graph.

        Returns
        -------
        `bool`
        """
        return (
            self.admits_series(print.series)
            and self.admits_expansion(print.expansion)
            and self.admits_set(print.set)
            and self.admits_card(print.card)
            and self.admits_print(print)
        )

    def admits_series(self, series: Series, /) -> bool:
        """True if this filter's series-level fields allow `series`."""
        return not self.series_ids or series.id in self.series_ids

    def admits_expansion(self, expansion: Expansion, /) -> bool:
        """True if this filter's expansion-level fields allow `expansion`."""
        return not self.expansion_ids or expansion.id in self.expansion_ids

    def admits_set(self, set: Set, /) -> bool:
        """True if this filter's set-level fields allow `set`."""
        return not self.set_ids or set.id in self.set_ids

    def admits_rarity(self, rarity: CardRarity, /) -> bool:
        """
        True if this filter's `rarities` field allows `rarity`.

        A partial test, not a level of its own: rarity is a card
        attribute, and the walk happens to reach a set's rarity buckets
        before the cards in them. An `include` naming rarities can skip a
        whole bucket on this alone, which is the difference between
        reading two buckets and reading twelve.
        """
        return not self.rarities or rarity in self.rarities

    def admits_card(self, card: Card, /) -> bool:
        """True if this filter's card-level fields allow `card`."""
        if self.card_ids and card.id not in self.card_ids:
            return False
        if self.is_secret is not None and card.is_secret is not self.is_secret:
            return False
        if self.rarities and card.rarity not in self.rarities:
            return False
        if self.artists and card.artist not in self.artists:
            return False
        if self.pokedex and not any(n in card.pokedex for n in self.pokedex):
            return False
        if self.supertypes and card.supertype not in self.supertypes:
            return False
        if self.subtypes and not card.subtypes & self.subtypes:
            return False
        if self.energies and not card.energy & self.energies:
            return False
        return True

    def admits_print(self, print: Print, /) -> bool:
        """True if this filter's print-level fields allow `print`."""
        if self.print_ids and print.id not in self.print_ids:
            return False
        if self.variants and print.variant not in self.variants:
            return False
        if self.flags and not print.has_flags(self.flags):
            return False
        return True
