from __future__ import annotations
from enum import Enum

from sqlalchemy.engine import Dialect
from sqlalchemy import (
    TypeDecorator,
    Float,
)

from database.errors import (
    DatabaseEncodeError,
    DatabaseDecodeError,
)


type BindValue = Enum | float | None


class FloatEnum(TypeDecorator):
    """
    TypeDecorator for float-based Enum classes.

    Stores the enum value as a plain Float in the database.
    Coerces to/from the enum at the Python layer on read.

    Raises ``EncodeError`` on unexpected input types and ``DecodeError``
    on unknown values read from the database.
    """

    impl     = Float
    cache_ok = True

    def __init__(self, enum_class: type[Enum]) -> None:
        self.enum_class = enum_class
        super().__init__()

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value:   BindValue,
        dialect: Dialect,
    ) -> float | None:
        if value is None:
            return None
        if not isinstance(value, (self.enum_class, float)):
            raise DatabaseEncodeError(
                expected  = [self.enum_class, float],
                got_type  = type(value).__name__,
                got_value = value,
            )
        return float(value)

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value:   float | None,
        dialect: Dialect,
    ) -> Enum | None:
        if value is None:
            return None
        try:
            return self.enum_class(value)
        except ValueError:
            raise DatabaseDecodeError(
                type_name = self.enum_class,
                value     = value,
            ) from None