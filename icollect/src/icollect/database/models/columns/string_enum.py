from __future__ import annotations
from enum import StrEnum

from sqlalchemy.engine import Dialect
from sqlalchemy import (
    TypeDecorator,
    String,
)

from database.errors import (
    DatabaseEncodeError,
    DatabaseDecodeError,
)


type BindValue = StrEnum | str | None


class StringEnum(TypeDecorator):
    """
    TypeDecorator for StrEnum enums.

    Stores the enum value as a plain String in the database.
    Coerces to/from the StrEnum at the Python layer on read.

    Raises ``DatabaseEncodeError`` on unexpected input types and 
    ``DatabaseDecodeError`` on unknown values read from the database.
    """

    impl     = String
    cache_ok = True

    def __init__(self, enum_class: type[StrEnum]) -> None:
        self.enum_class = enum_class
        super().__init__()

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value:   BindValue,
        dialect: Dialect,
    ) -> str | None:
        if value is None:
            return None
        if not isinstance(value, (self.enum_class, str)):
            raise DatabaseEncodeError(
                expected  = [self.enum_class, str],
                got_type  = type(value).__name__,
                got_value = value,
            )
        if isinstance(value, self.enum_class):
            return value.value
        return value

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value:   str | None,
        dialect: Dialect,
    ) -> StrEnum | None:
        if value is None:
            return None
        try:
            if hasattr(self.enum_class, "from_slug"):
                return self.enum_class.from_slug(value)
            return self.enum_class(value)
        except ValueError:
            raise DatabaseDecodeError(
                type_name = self.enum_class,
                value     = value,
            ) from None