from __future__ import annotations
from typing import Any
import uuid

from pydantic import GetCoreSchemaHandler
from pydantic_core.core_schema import (
    CoreSchema,
    no_info_plain_validator_function,
    plain_serializer_function_ser_schema,
    str_schema,
)


__all__ = (
    "ContentID",
    "SeriesID",
    "ExpansionID",
    "SetID",
    "CardID",
    "PrintID",
    "CopyID",
    "PlayerID",
    "ItemID",
)


# ── Content IDs ───────────────────────────────────────────────────────────────

class ContentID(str):
    """
    Base for every content identifier — Series, Expansion, Set, Card,
    Print.

    A real `str` subclass rather than a `type X = str` alias, so
    `SeriesID` and `CardID` are nominally distinct types to a static
    checker even though both are plain strings at runtime: passing a
    `SetID` where a `CardID` is expected is now a type error instead of
    silently accepted, since `str` alone was never distinguishable from
    any other entity's ID.

    Opaque by design. An earlier per-entity ID hierarchy in this
    codebase (`lib._types`, now retired) added properties that parsed
    structure out of the ID string itself — a card's expansion ID from
    its own prefix, a series' category from its own. That was already
    flagged as fragile where it existed (see the historical
    `Category.from_id`, itself deprecated) and nothing live still
    depended on it; every real call site reads the field from the row
    or the cached object instead. Not carried forward here — a
    subclass below adds nothing but a name.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({str.__str__(self)!r})"

    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler:     GetCoreSchemaHandler,
    ) -> CoreSchema:
        """
        Validate by constructing `cls(v)`; serialize via plain `str(v)`.

        Not `v.value` — that was `lib._types`' approach, and every one
        of its ID classes crashed on `model_dump()` because a bare
        `str` subclass has no `.value` to read.
        """
        return no_info_plain_validator_function(
            cls,
            serialization=plain_serializer_function_ser_schema(
                str, return_schema=str_schema(),
            ),
        )


class SeriesID(ContentID):
    """A series' unique identifier."""


class ExpansionID(ContentID):
    """An expansion's unique identifier."""


class SetID(ContentID):
    """A set's unique identifier."""


class CardID(ContentID):
    """A card's unique identifier."""


class PrintID(ContentID):
    """A card print's unique identifier."""


# ── Other IDs ─────────────────────────────────────────────────────────────────

type CopyID   = uuid.UUID
type PlayerID = str | int  # Matches discord Snowflake typing
type ItemID   = str