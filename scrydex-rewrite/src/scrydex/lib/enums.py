"""Keep API enum values outside the SDK's catalogue."""
from __future__ import annotations
from typing import TYPE_CHECKING
from functools import lru_cache
from enum import StrEnum
import logging

from pydantic_core import core_schema
from pydantic import ValidationError

if TYPE_CHECKING:
    from typing import (
        ClassVar,
        Mapping,
        Any,
    )
    from pydantic import GetCoreSchemaHandler
    from pydantic_core import CoreSchema
    from pydantic_core.core_schema import (
        ValidatorFunctionWrapHandler,
        ValidationInfo,
    )


__all__ = (
    "ScrydexEnum",
)


LOG = logging.getLogger(__name__)

PSEUDO_LIMIT = 1024
"""Maximum uncatalogued members per enum under the default lookup."""


class ScrydexEnum(StrEnum):
    """Base for every enum in the SDK.

    A value the enum does not know is logged at `WARNING` and admitted
    as a member of this enum rather than escaping it as a bare `str`, so
    one unrecognised classification does not cost the caller the rest of
    the response, and the field's annotation stays true.

    Such a member is built on first sight and interned. It is absent
    from ``__members__`` and from iteration, and `isinstance` holds,
    `value` and `name` both answer the raw string, and ``==`` against
    that string is `True`. `unknown` is what tells it from a catalogued
    member.

    Past `PSEUDO_LIMIT` distinct unknown values the enum stops growing
    and the value is kept as the raw `str` it arrived as.

    Only the enum itself is tolerant. A missing field or a sub-model
    that does not fit still fails.

    Attributes
    ----------
    __aliases__ : `Mapping[str, str]`
        Values the API also uses for a member, each mapped onto that
        member's own value. This is how a localised printing of a closed
        vocabulary resolves to the same member, so a caller never
        branches on the card's language. The localised string is not
        kept on the field. Empty by default.
    """

    __aliases__: ClassVar[Mapping[str, str]] = {}

    @property
    def unknown(self) -> bool:
        """Return whether this member represents an uncatalogued value.

        `False` for each declared member and `True` for each member
        created from an uncatalogued value.
        """
        # An uncatalogued value can match a declared member's name.
        return type(self).__members__.get(self._name_) is not self

    @classmethod
    def _missing_(cls, value: object) -> ScrydexEnum | None:
        """Resolve an alias or admit a new string within the member limit."""
        canonical = (
            cls.__aliases__.get(value) if isinstance(value, str) else None
        )
        if canonical is not None:
            return cls(canonical)
        # Anything but a string is the wrong shape, not an unknown
        # member, and is refused by answering `None` here.
        if not isinstance(value, str):
            return None
        if len(cls._value2member_map_) >= len(cls.__members__) + PSEUDO_LIMIT:
            return None
        # Built the way `enum` builds a flag combination it was never
        # declared with: the instance first, then the two attributes
        # `.name` and `.value` read. typeshed models neither assignment
        # nor the member map's value type, which is what both ignores
        # are for.
        member         = str.__new__(cls, value)
        member._name_  = value
        member._value_ = value  # type: ignore[assignment]
        # `setdefault` interns it, so the second sighting of the same
        # value is a dict hit and never reaches here again.
        return cls._value2member_map_.setdefault(  # type: ignore[return-value]
            value, member,
        )

    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source:  Any,
        handler: GetCoreSchemaHandler,
    ) -> CoreSchema:
        """Return the core schema, keeping a value the enum refused.

        Parameters
        ----------
        source : `Any`
            The type pydantic is building a schema for.
        handler : `GetCoreSchemaHandler`
            The handler that builds the enum's own schema.

        Returns
        -------
        `CoreSchema`
            The enum's schema, wrapped so that an uncatalogued value is
            logged once and a value past `PSEUDO_LIMIT` comes through
            as the raw `str`.
        """
        schema = handler(source)

        def keep_raw(
            value:    Any,
            validate: ValidatorFunctionWrapHandler,
            info:     ValidationInfo,
        ) -> Any:
            """Return the validated member, or the raw `str` where the
            enum refused a string past the member bound.
            """
            try:
                member = validate(value)
            except ValidationError:
                # `_missing_` admits an uncatalogued string, so this is
                # reached only for a value it refused: the wrong shape,
                # which re-raises, or a string past the member bound,
                # which falls back to the raw value.
                if not isinstance(value, str):
                    raise
                member = value
            if isinstance(member, cls) and not member.unknown:
                return member
            log_unknown(
                # `title` is the model class name, which pydantic puts
                # in the core config of whatever owns the field.
                (info.config or {}).get("title", "?"),
                info.field_name or "?",
                cls.__name__,
                str(member),
            )
            return member

        # An uncatalogued value is a member but a past-the-bound one is
        # a raw `str`, and the enum's own serialiser warns on every dump
        # of one of those. Passing the value through unchanged keeps
        # both: the member in Python mode, its string in JSON mode.
        return core_schema.with_info_wrap_validator_function(
            keep_raw,
            schema,
            serialization = core_schema.plain_serializer_function_ser_schema(
                lambda value: value, return_schema=core_schema.any_schema(),
            ),
        )


# A sweep validates one unknown value once per record. The cache turns
# that into one line per distinct value.
@lru_cache(maxsize=1024)
def log_unknown(model: str, field: str, enum: str, value: Any) -> None:
    """Report an enum value the SDK does not know, once per value.

    Parameters
    ----------
    model : `str`
        The model class the field belongs to.
    field : `str`
        The field the value arrived in.
    enum : `str`
        The enum that did not know it.
    value : `Any`
        The value itself.
    """
    LOG.warning(
        "%s.%s: %r is not a known %s, keeping the value",
        model, field, value, enum,
    )
