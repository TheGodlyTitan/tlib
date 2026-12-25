from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import String
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from database.errors import (
    DatabaseEncodeError,
    DatabaseDecodeError,
)


type TimezoneBindValue = ZoneInfo | str | None
type TimezoneResultValue = ZoneInfo | str | None


class TimezoneType(TypeDecorator):
    """
    Stores IANA timezone identifiers and returns ZoneInfo objects.
    """

    impl = String(64)
    cache_ok = True

    # ── Python → Database ─────────────────────────────────────────────────────

    def process_bind_param(
        self,
        value: TimezoneBindValue,
        dialect: Dialect,
    ) -> str | None:
        if value is None:
            return None

        if isinstance(value, ZoneInfo):
            return value.key

        if isinstance(value, str):
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError):
                raise DatabaseEncodeError(
                    expected=ZoneInfo,
                    got_type=type(value).__name__,
                    got_value=value,
                ) from None

            return value

        raise DatabaseEncodeError(
            expected=ZoneInfo,
            got_type=type(value).__name__,
            got_value=value,
        )

    # ── Database → Python ─────────────────────────────────────────────────────

    def process_result_value(
        self,
        value: TimezoneResultValue,
        dialect: Dialect,
    ) -> ZoneInfo | None:
        if value is None:
            return None

        try:
            return ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise DatabaseDecodeError(
                type_name=ZoneInfo,
                value=value,
            ) from None
