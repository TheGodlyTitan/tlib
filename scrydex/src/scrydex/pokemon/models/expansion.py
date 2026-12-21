from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.pokemon import Language, LanguageCode
from .base import PokemonModel
from scrydex.models import ExpansionEntity
from scrydex.lib import ApiDate


__all__ = (
    "PokemonExpansion",
    "PokemonExpansionTranslation",
)


class PokemonExpansionTranslation(PokemonModel):
    """One Pokemon TCG expansion's name in a second language."""

    name: str


class PokemonExpansion(ExpansionEntity, PokemonModel):
    """One Pokemon TCG expansion, as the API serves it.

    Attributes
    ----------
    fetched_at : `datetime`
        When the payload this expansion was built from was received.
        Added by the SDK; the API does not send it.
    """

    id:             str
    name:           str
    series:         str
    code:           str | None
    total:          int
    printed_total:  int | None
    language:       Language
    language_code:  LanguageCode
    release_date:   ApiDate
    is_online_only: bool
    # An expansion embedded in a card or a product arrives without them.
    logo:           HttpUrl | None = None
    symbol:         HttpUrl | None = None
    translation:    dict[str, PokemonExpansionTranslation] | None = None
    fetched_at:     datetime




