from __future__ import annotations
from enum import StrEnum, auto

from warnings import deprecated


class CardSupertype(StrEnum):
    """
    Represents the supertype of a card — the top-level classification.

    Values are stored as lowercase slugs in the database. Use the
    `label` property for human-readable display strings.
    """

    POKEMON = auto()
    TRAINER = auto()
    ENERGY  = auto()

    @classmethod
    def parse(cls, value: str) -> CardSupertype:
        """
        Parse a supertype string, normalising accents and case.

        Parameters
        ----------
        value : str
            The raw supertype string to parse (e.g. "Pokémon").

        Returns
        -------
        CardSupertype
            The matching supertype member.

        Raises
        ------
        ValueError
            If the normalised value doesn't match any member.
        """
        normalised = value.lower().replace("é", "e")
        return cls(normalised)

    @property
    def label(self) -> str:
        """
        Human-readable display label with special character support.

        Parameters
        ----------
        None

        Returns
        -------
        str
            The override label if one is defined for this member,
            otherwise the enum name title-cased.
        """
        return _SUPERTYPE_LABELS.get(self, self.name.title())

    @property
    def is_pokemon(self) -> bool:
        """
        Return True if this supertype is Pokémon.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if this member is POKEMON.
        """
        return self is CardSupertype.POKEMON

    @property
    def is_trainer(self) -> bool:
        """
        Return True if this supertype is Trainer.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if this member is TRAINER.
        """
        return self is CardSupertype.TRAINER

    @property
    def is_energy(self) -> bool:
        """
        Return True if this supertype is Energy.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if this member is ENERGY.
        """
        return self is CardSupertype.ENERGY

    @classmethod
    @deprecated("Use CardSupertype.parse() instead.")
    def from_str(cls, value: str) -> CardSupertype:
        """
        Parse a supertype string, normalising accents and case.

        .. deprecated::
            Use `parse()` instead.

        Parameters
        ----------
        value : str
            The raw supertype string to parse (e.g. "Pokémon").

        Returns
        -------
        CardSupertype
            The matching supertype member.

        Raises
        ------
        ValueError
            If the normalised value doesn't match any member.
        """
        return cls.parse(value)


_SUPERTYPE_LABELS: dict[CardSupertype, str] = {
    CardSupertype.POKEMON: "Pokémon",
}