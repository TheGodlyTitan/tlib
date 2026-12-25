from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lib.enums import (
        CardSupertype,
        CardSubtypes,
        CardEnergy,
        CardRarity,
        PrintFlags,
    )
    from .stats import CardStats, PrintStats
    from .card import Card
    from .print import Print


__all__ = (
    "CardCollection",
)


class CardCollection:
    """
    The card- and print-querying behaviour shared by every container in
    the catalog — category, series, expansion and set.

    In v1 this block was written out four times, once per container, at
    roughly 150 lines each. The four copies had already drifted: only
    `Set` exposed `get_cards_by_energy` groupings keyed the same
    way, `Series` recomputed `card_count` by summing children while
    `Expansion` cached it, and `available_rarities` survived on one
    class as a deprecated duplicate of `unique_rarities`. Stating it once
    here means there is nothing to drift.

    A plain mixin rather than a dataclass: it declares no fields, only
    methods over `cards` / `prints` / `card_stats` / `print_stats`, which
    each concrete container supplies as real slotted fields. That keeps
    the containers `frozen=True, slots=True` — genuinely read-only, and
    without a per-instance `__dict__`.

    Every method here scans the container's own tuple. That is deliberate:
    a set holds a few hundred cards, so a scan is trivially fast, and
    pre-grouping every dimension at every one of four levels is what made
    v1 expensive to build. Genuinely global questions — "every card at
    this rarity across the whole catalog" — are answered in O(1) by the
    store's indexes instead.
    """

    __slots__ = ()

    cards:       tuple[Card, ...]
    prints:      tuple[Print, ...]
    card_stats:  CardStats
    print_stats: PrintStats

    # ── Cards ─────────────────────────────────────────────────────────────────

    @property
    def card_count(self) -> int:
        """Total number of cards in this collection."""
        return self.card_stats.total

    def cards_by_rarity(self, rarity: CardRarity, /) -> tuple[Card, ...]:
        """
        Return every card at exactly the given rarity.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity to match.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if c.rarity is rarity)

    def cards_by_supertype(
        self,
        supertype: CardSupertype,
        /,
    ) -> tuple[Card, ...]:
        """
        Return every card of the given supertype.

        Parameters
        ----------
        supertype : `CardSupertype`
            The supertype to match.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if c.supertype is supertype)

    def cards_by_energy(self, energy: CardEnergy, /) -> tuple[Card, ...]:
        """
        Return every card sharing at least one energy type with `energy`.

        Parameters
        ----------
        energy : `CardEnergy`
            The bitmask to test against. Combine types with `|`.
            `CardEnergy.NONE` is zero and so matches nothing.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if c.energy & energy)

    def cards_by_subtype(
        self,
        subtypes: CardSubtypes,
        /,
    ) -> tuple[Card, ...]:
        """
        Return every card sharing at least one subtype with `subtypes`.

        Parameters
        ----------
        subtypes : `CardSubtypes`
            The bitmask to test against. `CardSubtypes.NONE` is zero and
            so matches nothing.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if c.subtypes & subtypes)

    def cards_by_artist(self, artist: str, /) -> tuple[Card, ...]:
        """
        Return every card illustrated by the given artist. Exact match.

        Parameters
        ----------
        artist : `str`
            The artist name to match.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if c.artist == artist)

    def cards_by_pokedex(self, number: int, /) -> tuple[Card, ...]:
        """
        Return every card featuring the given Pokedex number.

        Parameters
        ----------
        number : `int`
            The Pokedex number to match.

        Returns
        -------
        `tuple[Card, ...]`
            Matching cards, in catalog order.
        """
        return tuple(c for c in self.cards if number in c.pokedex)

    @property
    def secret_cards(self) -> tuple[Card, ...]:
        """Every secret-rare card in this collection."""
        return tuple(c for c in self.cards if c.is_secret)

    # ── Rarity Tiers ──────────────────────────────────────────────────────────

    @property
    def common_cards(self) -> tuple[Card, ...]:
        """Every card at a common rarity."""
        return tuple(c for c in self.cards if c.rarity.is_common())

    @property
    def uncommon_cards(self) -> tuple[Card, ...]:
        """Every card at an uncommon rarity."""
        return tuple(c for c in self.cards if c.rarity.is_uncommon())

    @property
    def rare_cards(self) -> tuple[Card, ...]:
        """Every card at a plain rare rarity."""
        return tuple(c for c in self.cards if c.rarity.is_rare())

    @property
    def rare_plus_cards(self) -> tuple[Card, ...]:
        """Every card above rare — holo, ultra, secret, illustration, …"""
        return tuple(c for c in self.cards if c.rarity.is_rare_plus())

    @property
    def promo_cards(self) -> tuple[Card, ...]:
        """Every card at a promotional rarity."""
        return tuple(c for c in self.cards if c.rarity.is_promo())

    # ── Supertypes ────────────────────────────────────────────────────────────

    @property
    def pokemon_cards(self) -> tuple[Card, ...]:
        """Every Pokemon card in this collection."""
        return tuple(c for c in self.cards if c.supertype.is_pokemon)

    @property
    def trainer_cards(self) -> tuple[Card, ...]:
        """Every Trainer card in this collection."""
        return tuple(c for c in self.cards if c.supertype.is_trainer)

    @property
    def energy_cards(self) -> tuple[Card, ...]:
        """Every Energy card in this collection."""
        return tuple(c for c in self.cards if c.supertype.is_energy)

    # ── Rarities Present ──────────────────────────────────────────────────────

    @property
    def rarities_present(self) -> frozenset[CardRarity]:
        """Every distinct rarity actually carried by a card here."""
        return frozenset(c.rarity for c in self.cards)

    @property
    def energies_present(self) -> frozenset[CardEnergy]:
        """
        Every distinct energy type actually carried by a card here.

        One entry per individual type, not per combination — a dual-type
        card contributes both of its types separately.
        """
        return frozenset(
            energy for card in self.cards for energy in card.energy
        )

    @property
    def artists(self) -> frozenset[str]:
        """Every distinct artist credited on a card here."""
        return frozenset(
            c.artist for c in self.cards if c.artist is not None
        )

    # ── Prints ────────────────────────────────────────────────────────────────

    @property
    def print_count(self) -> int:
        """Total number of prints across every card in this collection."""
        return self.print_stats.total

    @property
    def primary_prints(self) -> tuple[Print, ...]:
        """Every print with no variant label."""
        return tuple(p for p in self.prints if p.is_primary)

    @property
    def variant_prints(self) -> tuple[Print, ...]:
        """Every print carrying a variant label."""
        return tuple(p for p in self.prints if not p.is_primary)

    @property
    def promo_prints(self) -> tuple[Print, ...]:
        """Every print flagged as promotional."""
        return tuple(p for p in self.prints if p.flags.is_promo)

    @property
    def error_prints(self) -> tuple[Print, ...]:
        """Every print flagged as an error or misprint."""
        return tuple(p for p in self.prints if p.flags.is_error)

    @property
    def chase_prints(self) -> tuple[Print, ...]:
        """Every print flagged as a chase."""
        return tuple(p for p in self.prints if p.flags.is_chase)

    def prints_by_flags(
        self,
        flags: PrintFlags,
        /, *,
        strict: bool = False,
    ) -> tuple[Print, ...]:
        """
        Return every print matching the given flags.

        Parameters
        ----------
        flags : `PrintFlags`
            The bitmask to test against.
        strict : `bool`
            True requires an exact match with no extra bits set; False
            (the default) matches any overlap.

        Returns
        -------
        `tuple[Print, ...]`
            Matching prints, in catalog order.
        """
        return tuple(p for p in self.prints if p.has_flags(flags, strict=strict))

    def prints_by_variant(
        self,
        variant: str | None,
        /,
    ) -> tuple[Print, ...]:
        """
        Return every print with the given variant label.

        Parameters
        ----------
        variant : `str` | `None`
            The label to match. None matches the primary prints.

        Returns
        -------
        `tuple[Print, ...]`
            Matching prints, in catalog order.
        """
        return tuple(p for p in self.prints if p.variant == variant)
