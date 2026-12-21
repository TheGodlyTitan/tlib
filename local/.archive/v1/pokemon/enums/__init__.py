"""The Pokémon enums. One module per enum, re-exported here.

Five enums, which is models.md's list for this domain. ``CardSubtype`` and
``CardRarity`` were harvested from the stage 7 corpus rather than written
from one card, which is what Open Question 20 was waiting for: under D-9
every enum is strict, so a member list is a claim that the API sends
nothing else, and only a corpus can support that claim.

``rarity_code`` has no enum. It is 48 codes that include ``◇``, ``♛`` and
``れじぇんど``, it is not in models.md's enum list, and it says nothing
``rarity`` does not.
"""

from .card_type import CardType
from .rarity import CardRarity
from .regulation_mark import RegulationMark
from .subtype import CardSubtype
from .supertype import CardSupertype

__all__ = (
    "CardRarity",
    "CardSubtype",
    "CardSupertype",
    "CardType",
    "RegulationMark",
)
