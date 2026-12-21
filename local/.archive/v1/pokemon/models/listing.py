from __future__ import annotations

from ...models import ScrydexModel

__all__ = ("PokemonListing",)


class PokemonListing(ScrydexModel):
    """``GET /pokemon/v1/listings/{id}``. **The one unverified model in v1.0.**

    No listing response has ever been recorded, and not for want of
    spending: ``GET /pokemon/v1/listings/{id}`` is the only Pokémon
    endpoint with no collection beside it, nothing else the API serves
    carries a listing identifier, and so the stage 7 sweep had no id to
    ask for. Roadmap Open Question 22 is the record, and one identifier
    plus one credit closes it.

    What that means for a caller is worth stating plainly rather than
    leaving to be discovered: the field names here come from the SDK's own
    pre-capture notes, every one of them is optional below the identifier,
    and the cache keeps the raw response, so a shape this model has wrong
    raises ``ModelValidationError`` with the payload attached rather than
    losing it. Correcting it against a real response is a field addition,
    not a redesign.
    """

    id: str
    source: str | None = None
    card_id: str | None = None
    title: str | None = None
    variant: str | None = None
    company: str | None = None
    grade: str | None = None
    is_perfect: bool = False
    is_error: bool = False
    is_signed: bool = False
    url: str | None = None
    price: float | None = None
    currency: str | None = None
    # A date, served the way every other date in this API is: the
    # expansion's release_date is "2025/09/26", which is not ISO 8601 and
    # not what date would parse. str, until a real response says otherwise.
    sold_at: str | None = None
