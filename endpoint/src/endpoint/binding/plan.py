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


FEW_KEYWORDS = 16
"""How many keywords a call may give before a set is made to find them in."""


@dataclass(frozen=True, slots=True)
class BindingPlan:
    """Every argument of one operation, grouped by destination.

    Built when the operation is first used at a mount point. Calling an
    operation reads this plan rather than re-inspecting the signature.

    Attributes
    ----------
    name : `str`
        The declaration's qualified name, which each error starts with.
    accepted : `tuple[str, ...]`
        Every parameter name, in declaration order.
    positional : `tuple[str, ...]`
        Those a caller may pass by position. A keyword-only one is absent.
    options : `str` | `None`
        The parameter taking a `RequestOptions`, which configures the
        call and is not sent. `None` where the operation declares none.
    """

    name:       str
    accepted:   tuple[str, ...]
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
            takes, if a keyword is not a declared parameter, if one
            parameter is supplied twice, or if a required parameter is
            missing.
        """
        if len(args) > len(self.positional):
            raise RequestValidationError(
                f"{self.name}: takes {len(self.positional)} positional "
                f"argument(s), {len(args)} given",
            )

        values: dict[str, object] = dict(zip(self.positional, args))

        # A few names are found sooner in the tuple than a set is made.
        few      = len(kwargs) <= FEW_KEYWORDS
        accepted = self.accepted if few else frozenset(self.accepted)
        for name, value in kwargs.items():
            # Both, as a `str` subclass may hash unlike the name it equals.
            if name not in accepted and name not in self.accepted:
                known = ", ".join(self.accepted) or "none"
                raise RequestValidationError(
                    f"{self.name}: unexpected argument {name!r}; declared: "
                    f"{known}",
                )
            if name in values:
                raise RequestValidationError(
                    f"{self.name}: argument {name!r} supplied both by "
                    f"position and by keyword",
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
                f"{self.name}: missing required argument(s): {listed}",
            )

        return values
