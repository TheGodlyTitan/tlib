from __future__ import annotations
from typing import ClassVar

from endpoint import AsyncResource, mount, Response

from .records import PagesAPI, RecordsAPI


__all__ = (
    "ExpansionsAPI",
    "CardsAPI",
    "GameAPI",
)


class CardsAPI(RecordsAPI):
    """One game's cards."""

    PATH: ClassVar[str] = "/cards"

    @mount("/{card_id}/listings")
    def listings(self) -> PagesAPI: ...


class ExpansionsAPI(RecordsAPI):
    """One game's expansions, and what each one holds."""

    PATH: ClassVar[str] = "/expansions"

    @mount("/{expansion_id}/cards")
    def cards(self) -> PagesAPI: ...

    @mount("/{expansion_id}/sealed")
    def sealed(self) -> PagesAPI: ...


class GameAPI(AsyncResource[Response]):
    """Everything any game serves.

    Which game serves what is the namespace's to know, not this class's.
    """

    @mount()
    def cards(self) -> CardsAPI: ...

    @mount()
    def expansions(self) -> ExpansionsAPI: ...

    @mount("/sealed")
    def sealed(self) -> RecordsAPI: ...
