from __future__ import annotations

from pydantic import HttpUrl

from scrydex.lib import (
    ImageType,
    ImageSize,
)

from .tcg import TCGModel
from .shared import SharedModel


__all__ = (
    "CardImage",
)


class CardImage[D: TCGModel](SharedModel):
    """One image of a card, at three sizes.

    Shared by every game and scoped to one by subscription, so the
    images on a Pokemon card are `CardImage[PokemonModel]` and are
    `PokemonModel` instances.

    Attributes
    ----------
    type : `ImageType` | `None`
        Which face the image shows. `None` on a printing the API serves
        an untyped image for.
    """

    type:   ImageType | None = None
    small:  HttpUrl
    medium: HttpUrl
    large:  HttpUrl

    def get_url(self, size: ImageSize = ImageSize.LARGE) -> HttpUrl:
        """Return this image's URL at one size.

        Parameters
        ----------
        size : `ImageSize`
            Which rendered size to read. Defaults to `ImageSize.LARGE`.

        Returns
        -------
        `HttpUrl`
            The URL the API serves that size at.
        """
        url: HttpUrl = getattr(self, size.value)
        return url
