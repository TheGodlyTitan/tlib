"""Holds the FRED models, as msgspec structs shared by JSON and XML."""
from __future__ import annotations
from datetime import date
from enum import StrEnum

from msgspec import Struct, field


__all__ = (
    "Observations",
    "Observation",
    "SeriesList",
    "FileType",
    "Series",
)


class FileType(StrEnum):
    """The format a response arrives in."""

    JSON = "json"
    XML  = "xml"


class Series(Struct):
    """One economic series."""

    id:                str
    title:             str
    observation_start: date
    observation_end:   date
    frequency:         str
    units:             str
    popularity:        int
    notes:             str | None = None


class SeriesList(Struct):
    """The envelope around series. The API spells its key ``seriess``."""

    series: list[Series] = field(name="seriess")


class Observation(Struct):
    """One value on one date."""

    date:  date
    value: str

    @property
    def number(self) -> float | None:
        """Return the value, or `None` where FRED reports it missing."""
        return None if self.value == "." else float(self.value)


class Observations(Struct):
    """One page of a series' values."""

    count:        int
    offset:       int
    limit:        int
    units:        str
    observations: list[Observation] = []

    @property
    def items(self) -> list[Observation]:
        """Return this page's items, for ``.items()`` to walk."""
        return self.observations
