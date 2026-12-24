"""Lists the operations a client declares, and those nothing called."""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import PathTemplate
from endpoint.binding import declared_members
from endpoint.clients import BaseClient
from endpoint.mounts import Mount
from endpoint.operations import BaseOperation, fixed_key

from .operation_info import OperationInfo

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from typing import Any
    from endpoint.components import BaseComponent


__all__ = (
    "uncalled_operations",
    "walk_operations",
    "list_operations",
)


def list_operations(
    client: BaseClient | type[BaseClient],
) -> list[OperationInfo]:
    """Return every operation reachable from a client or its class.

    A component mounted beneath itself is listed once and not again. Each
    of an operation's `formats` is listed beside it.
    """
    kind = client if isinstance(client, type) else type(client)
    return [info for _, info in walk_operations(kind)]


def uncalled_operations(
    client:  BaseClient,
    *others: BaseClient,
) -> list[OperationInfo]:
    """Return the operations none of these clients has called.

    An operation counts as called once its request was built, whatever
    came back. One whose arguments were refused does not. Each mount of a
    component counts apart, and two operations whose paths look alike are
    told apart. Calls made with ``request`` or ``follow`` name no
    operation, so they do not count.

    Parameters
    ----------
    others
        Further clients of the same class, for calls spread over several.

    Examples
    --------
    .. code-block:: python

        def test_every_operation_is_called():
            api = Blog(transport=MockTransport(ROUTES))
            for call in CALLS:
                call(api)
            assert uncalled_operations(api) == []
    """
    called = {
        key for each in (client, *others) for key in each.runtime.called
    }
    return [
        info for key, info in walk_operations(type(client))
        if key not in called
    ]


def walk_operations(
    kind:    type[Any],
    prefix:  PathTemplate | None              = None,
    lineage: tuple[type[BaseComponent], ...]  = (),
    name:    str                              = "",
    fixed:   Mapping[str, object] | None      = None,
) -> Iterator[tuple[tuple[object, ...], OperationInfo]]:
    """Yield each operation beneath one class, with what counts a call to it.

    That is its `call_key` and the values the mounts above it fix.
    """
    prefix = prefix or PathTemplate.parse("/")
    fixed  = fixed or {}
    values = fixed_key(fixed)
    for attribute, value in declared_members(kind).items():
        if isinstance(value, BaseOperation):
            path = prefix.join(value.declared).template
            yield (value.call_key(prefix, lineage), values), OperationInfo(
                name   = f"{name}{attribute}",
                method = value.method,
                path   = path,
            )
            for form in value.formats:
                other = value.in_format(form)
                yield (other.call_key(prefix, lineage), values), OperationInfo(
                    name   = f"{name}{attribute}.using({form.accept})",
                    method = value.method,
                    path   = path,
                )
        elif isinstance(value, Mount):
            child = value.resolve_child()
            if child in lineage:
                continue
            yield from walk_operations(
                child,
                prefix.join(value.template()),
                (*lineage, child),
                f"{name}{attribute}.",
                {**fixed, **value.statics},
            )
