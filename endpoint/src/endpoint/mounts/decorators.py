from __future__ import annotations
from typing import TYPE_CHECKING, overload

from .mount import Mount

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.components import BaseComponent


__all__ = (
    "namespace",
    "resource",
)


@overload
def namespace[CompT: BaseComponent](
    path: str | None,
    /,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
@overload
def namespace[CompT: BaseComponent](
    *,
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
def namespace[CompT: BaseComponent](
    path: Any = ...,
    /,
    **statics: Any,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a namespace on a client, at `path`.

    Keyword arguments beyond `path` are static bindings: path parameters
    fixed at declaration time, which the caller never supplies.

    Parameters
    ----------
    path
        Where to mount, relative to the client's host. `None` uses the
        component's own `PATH`.
        Passed by position, it leaves the keyword `path` free to fix a
        placeholder of that name.

    Examples
    --------
    .. code-block:: python

        class Congress(Client):
            HOST = "https://api.congress.gov"

            @namespace(path="/{version}/bill", version="v3")
            def bills(self) -> Bills: ...
    """
    where = statics.pop("path", None) if path is ... else path

    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=where, kind="namespace", fn=fn, statics=statics)
    return decorate


@overload
def resource[CompT: BaseComponent](
    path: str | None,
    /,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
@overload
def resource[CompT: BaseComponent](
    *,
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
def resource[CompT: BaseComponent](
    path: Any = ...,
    /,
    **statics: Any,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a resource beneath a namespace or another resource.

    Takes the same arguments as `namespace`. The two differ only in
    where they are legal, which `check_mount` enforces while the class
    is being defined.

    Examples
    --------
    .. code-block:: python

        class Bills(Namespace[Bill]):
            @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
            def actions(self) -> Actions: ...
    """
    where = statics.pop("path", None) if path is ... else path

    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=where, kind="resource", fn=fn, statics=statics)
    return decorate
