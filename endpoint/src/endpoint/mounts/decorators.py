from __future__ import annotations
from typing import TYPE_CHECKING

from .mount import Mount

if TYPE_CHECKING:
    from collections.abc import Callable
    from endpoint.components import BaseComponent


__all__ = (
    "namespace",
    "resource",
)


def namespace[CompT: BaseComponent](
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a namespace on a client, at `path`.

    Keyword arguments beyond `path` are static bindings: path parameters
    fixed at declaration time, which the caller never supplies.

    Parameters
    ----------
    path
        Where to mount, relative to the client's host. `None` uses the
        component's own `PATH`.

    Examples
    --------
    .. code-block:: python

        class Congress(Client):
            HOST = "https://api.congress.gov"

            @namespace(path="/{version}/bill", version="v3")
            def bills(self) -> Bills: ...
    """
    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=path, kind="namespace", fn=fn, statics=statics)
    return decorate


def resource[CompT: BaseComponent](
    path: str | None = None,
    **statics: object,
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
    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=path, kind="resource", fn=fn, statics=statics)
    return decorate
