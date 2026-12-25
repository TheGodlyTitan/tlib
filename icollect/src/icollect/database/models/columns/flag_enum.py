from __future__ import annotations
from enum import IntFlag

from sqlalchemy.engine import Dialect
from sqlalchemy import (
    TypeDecorator,
    BigInteger
)

from database.errors import (
    DatabaseEncodeError,
    DatabaseDecodeError,
)


type BindValue = IntFlag | int | None


class FlagEnum(TypeDecorator):
    """
    TypeDecorator for IntFlag enums.

    Stores the flag value as a BigInteger in the database.
    None is treated as the zero flag value rather than NULL.

    Raises ``EncodeError`` on unexpected input types and ``DecodeError``
    on unknown values read from the database.
    """

    impl     = BigInteger
    cache_ok = True

    def __init__(self, flag_class: type[IntFlag]) -> None:
        self.flag_class = flag_class
        super().__init__()

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value:   BindValue,
        dialect: Dialect,
    ) -> int:
        if value is None:
            return 0
        if not isinstance(value, (self.flag_class, int)):
            raise DatabaseEncodeError(
                expected  = [self.flag_class, int],
                got_type  = type(value).__name__,
                got_value = value,
            )
        return int(value)

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value:   int | None,
        dialect: Dialect,
    ) -> IntFlag:
        if value is None:
            return self.flag_class(0)
        try:
            return self.flag_class(value)
        except ValueError:
            raise DatabaseDecodeError(
                type_name = self.flag_class,
                value     = value,
            ) from None