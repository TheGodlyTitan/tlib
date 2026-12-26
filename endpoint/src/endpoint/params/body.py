from __future__ import annotations
from dataclasses import dataclass

from endpoint.errors import DefinitionError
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
        JSON; ``multipart/form-data`` sends it as parts, which are files
        or plain fields; any type with a registered codec goes through
        that. A `bytes` value is sent as it is under every type but
        multipart, and so is an open binary file. An iterator of `bytes`
        is, under a type that nothing encodes. Files and iterators are read
        as they are sent, and never sent twice.
    """

    media_type: str = JSON_MEDIA

    def __post_init__(self) -> None:
        # The first positional argument is ``alias``, so ``Body(FORM_MEDIA)``
        # would otherwise send JSON without a word.
        if self.alias is not None:
            raise DefinitionError(
                f"a body has no wire name, but Body was given {self.alias!r}; "
                f"pass the format as Body(media_type=...)",
            )

    @property
    def location(self) -> Location:
        return Location.BODY
