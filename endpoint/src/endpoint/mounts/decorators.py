from __future__ import annotations
from typing import TYPE_CHECKING, overload

from endpoint.binding import check_called

from .declared import Mount

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.components import BaseComponent


__all__ = (
    "mount",
)


@overload
def mount[CompT: BaseComponent](
    path: str | None,
    /,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
@overload
def mount[CompT: BaseComponent](
    *,
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]: ...
def mount[CompT: BaseComponent](
    path: Any = ...,
    /,
    **statics: Any,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a component on a client or another component, at `path`.

    Keyword arguments beyond `path` are static bindings: path parameters
    fixed at declaration time, which the caller never supplies.

    Parameters
    ----------
    path
        Where to mount, relative to the client's host or the parent
        component's path. `None` uses the component's own `PATH`.
        Passed by position, it leaves the keyword `path` free to fix a
        placeholder of that name.

    Examples
    --------
    .. code-block:: python

        class Bills(Resource[Bill]):
            @mount(path="/{congress}/{bill_type}/{bill_number}/actions")
            def actions(self) -> Actions: ...

        class Congress(Client):
            HOST = "https://api.congress.gov"

            @mount(path="/{version}/bill", version="v3")
            def bills(self) -> Bills: ...
    """
    where = statics.pop("path", None) if path is ... else path
    check_called("mount", where)

    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=where, fn=fn, statics=statics)
    return decorate
