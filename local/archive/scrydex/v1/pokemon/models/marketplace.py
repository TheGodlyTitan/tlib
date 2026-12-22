from __future__ import annotations

from ...models import ScrydexModel

__all__ = ("PokemonMarketplace",)


class PokemonMarketplace(ScrydexModel):
    name: str
    product_id: str
    purchase_url: str
