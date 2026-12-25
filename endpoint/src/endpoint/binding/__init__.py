"""Holds the rule that turns a declared signature into a request plan.

An operation declares its arguments as an ordinary Python signature. This
module decides, once per declaration, where each argument goes: into the
path, the query string, a header, or the body.

The rule has two halves, and the explicit half always wins:

1. A parameter annotated `Annotated[T, Query()]` -- or `Path`, `Header`,
   `Body` -- goes where its marker says.
2. A parameter with no marker, annotated or not, is a path parameter if
   its name matches a ``{placeholder}`` anywhere in the resolved path.
   One named ``body`` is the body. Everything else is a query parameter.

Inference is the convenience; a marker is the contract. Every example in
``docs/operations.md`` writes markers, so inference never carries weight
an SDK cannot see.
"""
from endpoint.adapters import (
    fill_parameters,
    type_arguments,
    own_parameters,
    bind_defaults,
)

from .declaration import (
    declared_members,
    declared_params,
    Declaration,
    check_called,
    check_name,
)
from .argument import ArgumentSpec
from .generics import (
    open_parameters,
    type_argument,
)
from .plan import BindingPlan
from .hints import (
    written_annotations,
    UNRESOLVED,
    type_hints,
)
from .resolve import plan_binding


__all__ = (
    "written_annotations",
    "declared_members",
    "declared_params",
    "fill_parameters",
    "open_parameters",
    "type_arguments",
    "own_parameters",
    "bind_defaults",
    "type_argument",
    "ArgumentSpec",
    "plan_binding",
    "check_called",
    "BindingPlan",
    "Declaration",
    "UNRESOLVED",
    "check_name",
    "type_hints",
)
