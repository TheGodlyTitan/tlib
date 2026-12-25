from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from typing import Iterable
    from .card import Card
    from .print import Print


__all__ = (
    "CardStats",
    "PrintStats",
)


# ── Cards ─────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class CardStats:
    """
    Counts describing a collection of cards, computed once at build time.

    In v1 every container (category, series, expansion, set) carried its
    own copy of a dozen `*_card_count` properties, each recomputing a
    filtered list on access — the same block of code duplicated four
    times over. Counts are what callers overwhelmingly want, they are
    just integers, and they never change once the cache is built, so
    they are computed once here and read for free everywhere.

    Filtered *lists* are still produced on demand by
    `CardCollection` — those are larger and wanted far less often.

    Attributes
    ----------
    total : `int`
        Every card in the collection.
    secret : `int`
        Cards numbered beyond the official set total.
    common, uncommon, rare, rare_plus, promo : `int`
        Counts per rarity tier, as classified by `CardRarity`. The tiers
        are not a partition — `promo` overlaps nothing else, and
        `rare_plus` covers everything above `rare`.
    pokemon, trainer, energy : `int`
        Counts per supertype. These do partition the collection.
    """

    total:     int = 0
    secret:    int = 0

    common:    int = 0
    uncommon:  int = 0
    rare:      int = 0
    rare_plus: int = 0
    promo:     int = 0

    pokemon:   int = 0
    trainer:   int = 0
    energy:    int = 0

    @classmethod
    def of(cls, cards: Iterable[Card]) -> CardStats:
        """
        Tally a collection of cards in a single pass.

        Parameters
        ----------
        cards : `Iterable[Card]`
            The cards to count.

        Returns
        -------
        `CardStats`
            The tallies.
        """
        total = secret = 0
        common = uncommon = rare = rare_plus = promo = 0
        pokemon = trainer = energy = 0

        for card in cards:
            total += 1
            if card.is_secret:
                secret += 1

            rarity = card.rarity
            if rarity.is_common():
                common += 1
            elif rarity.is_uncommon():
                uncommon += 1
            elif rarity.is_rare():
                rare += 1
            if rarity.is_promo():
                promo += 1
            if rarity.is_rare_plus():
                rare_plus += 1

            supertype = card.supertype
            if supertype.is_pokemon:
                pokemon += 1
            elif supertype.is_trainer:
                trainer += 1
            elif supertype.is_energy:
                energy += 1

        return cls(
            total=total, secret=secret,
            common=common, uncommon=uncommon, rare=rare,
            rare_plus=rare_plus, promo=promo,
            pokemon=pokemon, trainer=trainer, energy=energy,
        )


# ── Prints ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class PrintStats:
    """
    Counts describing a collection of prints, computed once at build time.

    Attributes
    ----------
    total : `int`
        Every print in the collection.
    primary : `int`
        Prints with no variant — one per card that has one.
    variant : `int`
        Prints carrying a variant label.
    promo, error, chase : `int`
        Counts per `PrintFlags` marker. These overlap freely: one print
        may be both a promo and a chase.
    """

    total:   int = 0
    primary: int = 0
    variant: int = 0

    promo:   int = 0
    error:   int = 0
    chase:   int = 0

    @classmethod
    def of(cls, prints: Iterable[Print]) -> PrintStats:
        """
        Tally a collection of prints in a single pass.

        Parameters
        ----------
        prints : `Iterable[Print]`
            The prints to count.

        Returns
        -------
        `PrintStats`
            The tallies.
        """
        total = primary = variant = 0
        promo = error = chase = 0

        for print_ in prints:
            total += 1
            if print_.is_primary:
                primary += 1
            else:
                variant += 1

            flags = print_.flags
            if flags.is_promo:
                promo += 1
            if flags.is_error:
                error += 1
            if flags.is_chase:
                chase += 1

        return cls(
            total=total, primary=primary, variant=variant,
            promo=promo, error=error, chase=chase,
        )
