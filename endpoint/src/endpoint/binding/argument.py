from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from inspect import Parameter

if TYPE_CHECKING:
    from typing import Any
    from endpoint.params import (
        Location,
        Param,
    )


__all__ = (
    "ArgumentSpec",
)


@dataclass(frozen=True, slots=True)
class ArgumentSpec:
    """One declared argument and where it goes in the request.

    Attributes
    ----------
    name : `str`
        The Python parameter name, which is also the keyword a caller
        may pass it under.
    wire : `str`
        The name sent to the API, after any alias or header
        normalisation.
    marker : `Param`
        The resolved marker, whether written by the SDK or inferred.
    default : `Any`
        The declared default, or `Parameter.empty` where the parameter is
        required.
    """

    name:    str
    wire:    str
    marker:  Param
    default: Any

    @property
    def is_required(self) -> bool:
        """Return whether a caller must supply this argument."""
        return self.default is Parameter.empty

    @property
    def location(self) -> Location:
        """Return the request component this argument targets."""
        return self.marker.location
