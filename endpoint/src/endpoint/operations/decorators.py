from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate, cast

from .blocking import Operation
from .awaited import AsyncOperation

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.messages import OpMethod
    from endpoint.components import SyncComponent
    from .declarator import AsyncDeclarator


__all__ = (
    "async_operation",
    "operation",
)


def operation[OwnerT: SyncComponent, **P, T](
    method:     str | OpMethod,
    path:       str                                     = "/",
    response:   Any                                     = None,
    status:     int | None                              = None,
    errors:     Mapping[int, ErrorRule]                 = {},
    auth:       bool | None                             = None,
    media_type: str | None                              = None,
    retry:      bool | None                             = None,
) -> Callable[
    [Callable[Concatenate[OwnerT, P], T]],
    Operation[OwnerT, P, T],
]:
    """Declare one blocking API call on a namespace or resource.

    The decorated function's body is never executed. Its signature says
    what the caller passes, its return annotation says what comes back,
    and both are read once when the operation is first used.

    Parameters
    ----------
    path
        The operation's path relative to its component's. Defaults to
        the component's own path.
    response
        The response model, where it differs from the return
        annotation. `None` reads the annotation, then the component's
        `MODEL`.
    status
        The single status treated as success. `None` accepts any 2xx,
        which is what a read operation usually wants.
    errors
        Status-to-exception overrides for this operation alone. These
        win over the component's own map.
    auth
        Whether to send credentials. `None` inherits the component's
        `AUTH`, and a component declaring none sends them.
    media_type
        The response media type to ask for, sent as ``Accept``. A body
        labelled as another type raises `ResponseDecodingError`.
    retry
        Whether the client's retry policy may repeat this call. `None`
        allows it for an idempotent method, or any method carrying an
        idempotency key.

    Examples
    --------
    .. code-block:: python

        class Servers(Namespace[Server]):
            PATH = "/servers"

            @operation(OpMethod.GET, "/{server_id}")
            def retrieve(self, server_id: str) -> Server: ...
    """
    def decorate(
        fn: Callable[Concatenate[OwnerT, P], T],
    ) -> Operation[OwnerT, P, T]:
        return Operation(
            method     = method,
            path       = path,
            fn         = fn,
            response   = response,
            status     = status,
            errors     = errors,
            auth       = auth,
            media_type = media_type,
            retry      = retry,
        )
    return decorate


def async_operation(
    method:     str | OpMethod,
    path:       str                                     = "/",
    response:   Any                                     = None,
    status:     int | None                              = None,
    errors:     Mapping[int, ErrorRule]                 = {},
    auth:       bool | None                             = None,
    media_type: str | None                              = None,
    retry:      bool | None                             = None,
) -> AsyncDeclarator:
    """Declare one awaited API call on an async namespace or resource.

    Takes the same arguments as `operation` and differs only in that the
    call it produces must be awaited. The declaration may be written
    ``def`` or ``async def``.

    Examples
    --------
    .. code-block:: python

        class Servers(AsyncNamespace[Server]):
            PATH = "/servers"

            @async_operation(OpMethod.GET, "/{server_id}")
            def retrieve(self, server_id: str) -> Server: ...
    """
    def decorate(fn: Callable[..., Any]) -> AsyncOperation[Any, ..., Any]:
        return AsyncOperation(
            method     = method,
            path       = path,
            fn         = fn,
            response   = response,
            status     = status,
            errors     = errors,
            auth       = auth,
            media_type = media_type,
            retry      = retry,
        )
    return cast("AsyncDeclarator", decorate)
