from __future__ import annotations
from dataclasses import dataclass

from endpoint.messages import JSON_MEDIA

from .location import Location
from .base import Param


__all__ = (
    "Body",
)


@dataclass(frozen=True, slots=True)
class Body(Param):
    """Marks an argument as the request body.

    Attributes
    ----------
    media_type : `str`
        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as files; any type with a
        registered codec goes through that. A `bytes` value is sent as
        it is under every type but multipart.
    """

    media_type: str = JSON_MEDIA

    @property
    def location(self) -> Location:
        return Location.BODY
