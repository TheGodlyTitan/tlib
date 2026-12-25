from __future__ import annotations
from enum import IntEnum

from sqlalchemy.engine import Dialect
from sqlalchemy import (
    TypeDecorator,
    Integer,
)

from database.errors import (
    DatabaseEncodeError,
    DatabaseDecodeError,
)


type BindValue = IntEnum | int | None


class IntegerEnum(TypeDecorator):
    """
    TypeDecorator for IntEnum enums.

    Stores the enum value as a plain Integer in the database.
    Coerces to/from the IntEnum at the Python layer on read.

    Raises ``EncodeError`` on unexpected input types and ``DecodeError``
    on unknown values read from the database.
    """

    impl     = Integer
    cache_ok = True

    def __init__(self, enum_class: type[IntEnum]) -> None:
        self.enum_class = enum_class
        super().__init__()

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value:   BindValue,
        dialect: Dialect,
    ) -> int | None:
        if value is None:
            return None
        if not isinstance(value, (self.enum_class, int)):
            raise DatabaseEncodeError(
                expected  = [self.enum_class, int],
                got_type  = type(value).__name__,
                got_value = value,
            )
        return int(value)

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value:   int | None,
        dialect: Dialect,
    ) -> IntEnum | None:
        if value is None:
            return None
        try:
            return self.enum_class(value)
        except ValueError:
            raise DatabaseDecodeError(
                type_name = self.enum_class,
                value     = value,
            ) from None