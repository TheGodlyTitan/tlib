from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from endpoint.errors import RequestValidationError
from endpoint.params import Location

if TYPE_CHECKING:
    from collections.abc import Container, Sequence, Mapping
    from .argument import ArgumentSpec


__all__ = (
    "BindingPlan",
)


@dataclass(frozen=True, slots=True)
class BindingPlan:
    """Every argument of one operation, grouped by destination.

    Built once when the operation is declared. Calling an operation reads
    this plan rather than re-inspecting the signature.

    Attributes
    ----------
    positional : `tuple[str, ...]`
        Parameter names in declaration order, so positional arguments at
        a call site map to the right names.
    options : `str` | `None`
        The parameter taking a `RequestOptions`, which configures the
        call and is not sent. `None` where the operation declares none.
    """

    positional: tuple[str, ...]
    path:       tuple[ArgumentSpec, ...]
    query:      tuple[ArgumentSpec, ...]
    headers:    tuple[ArgumentSpec, ...]
    body:       ArgumentSpec | None
    options:    str | None = None

    @property
    def specs(self) -> tuple[ArgumentSpec, ...]:
        """Return every argument spec, path first and body last."""
        ordered = [*self.path, *self.query, *self.headers]
        if self.body is not None:
            ordered.append(self.body)
        return tuple(ordered)

    def arguments(
        self,
        args:   Sequence[object],
        kwargs: Mapping[str, object],
        bound:  Container[str] = (),
    ) -> dict[str, object]:
        """Return one call's arguments as a name-to-value mapping.

        Positional arguments are matched to `positional` in order, then
        keyword arguments are merged over them. Declared defaults fill
        anything the caller omitted.

        Parameters
        ----------
        bound
            Path parameters the component already holds. One the caller
            omits is left out of the result, so the bound value stands.

        Raises
        ------
        `RequestValidationError`
            If more positional arguments are supplied than the operation
            declares, if a keyword is not a declared parameter, if one
            parameter is supplied twice, or if a required parameter is
            missing.
        """
        if len(args) > len(self.positional):
            raise RequestValidationError(
                f"operation takes {len(self.positional)} argument(s), "
                f"{len(args)} given",
            )

        values: dict[str, object] = dict(zip(self.positional, args))

        for name, value in kwargs.items():
            if name not in self.positional:
                known = ", ".join(self.positional) or "none"
                raise RequestValidationError(
                    f"unexpected argument {name!r}; declared: {known}",
                )
            if name in values:
                raise RequestValidationError(
                    f"argument {name!r} supplied both by position and by "
                    f"keyword",
                )
            values[name] = value

        missing: list[str] = []
        for spec in self.specs:
            if spec.name in values:
                continue
            if spec.location is Location.PATH and spec.wire in bound:
                continue
            if spec.is_required:
                missing.append(spec.name)
            else:
                values[spec.name] = spec.default

        if missing:
            listed = ", ".join(sorted(missing))
            raise RequestValidationError(
                f"missing required argument(s): {listed}",
            )

        return values
