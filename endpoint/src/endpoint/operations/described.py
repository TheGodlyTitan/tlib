from __future__ import annotations
from typing import TYPE_CHECKING, Any
from inspect import signature

if TYPE_CHECKING:
    from collections.abc import Callable
    from inspect import Signature


__all__ = (
    "DescribedWalk",
)


class DescribedWalk:
    """Calls one page walk, and reports the parameters of its operation.

    Parameters
    ----------
    walk
        The method a call runs.
    call
        The bound call of the same operation. Its annotations are read
        only when asked for, since they may not resolve at runtime.
    kind
        What the walk returns, `Iterator` or `AsyncIterator`.
    by_item
        Whether it yields the items of a page, whose type an operation
        does not declare, and not the page.
    """

    def __init__(
        self,
        walk:    Callable[..., Any],
        call:    Callable[..., Any],
        kind:    Any,
        by_item: bool = False,
    ) -> None:
        self.walk     = walk
        self.kind     = kind
        self.by_item  = by_item
        self.__name__ = walk.__name__
        self.__doc__  = walk.__doc__
        # `get_type_hints` resolves names where this one was declared.
        self.__wrapped__     = call
        self.__type_params__ = call.__type_params__

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.walk(*args, **kwargs)

    @property
    def __signature__(self) -> Signature:
        """Return the operation's signature, returning an iterator."""
        declared = signature(self.__wrapped__)
        page     = declared.return_annotation
        if page is declared.empty:
            page = Any
        return declared.replace(return_annotation=self.returned(page))

    @property
    def __annotations__(self) -> dict[str, Any]:  # type: ignore[override]
        """Return the operation's annotations, returning an iterator."""
        declared = self.__wrapped__.__annotations__
        return {**declared, "return": self.returned(declared.get("return", Any))}

    def returned(self, page: Any) -> Any:
        """Return the type of a walk over pages of one type."""
        return self.kind[Any if self.by_item else page]
