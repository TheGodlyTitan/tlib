from __future__ import annotations

from ...models import ScrydexModel

__all__ = ("PokemonExpansion",)


class PokemonExpansion(ScrydexModel):

    # The projection of cache.md "Entity rows". A table exists where a
    # model exists — ``scrydex_pokemon_expansions`` and never
    # ``scrydex_expansions`` — for the reason models.md gives for there
    # being no shared card parent: domains are independent schemas that
    # happen to overlap. Written from two sources, the expansions endpoint
    # and the block embedded in every card, which is what turns 5.53 MB of
    # duplicated expansions into 73 KB of distinct ones.
    __table__ = "scrydex_pokemon_expansions"
    __key__ = ("id", "language_code")
    __columns__ = (
        "name",
        "code",
        "series",
        "total",
        "printed_total",
        "release_date",
    )

    id: str
    name: str
    series: str | None = None
    code: str | None = None
    total: int | None = None
    printed_total: int | None = None
    language: str | None = None
    language_code: str | None = None
    release_date: str | None = None
    is_online_only: bool = False
    logo: str | None = None
    symbol: str | None = None