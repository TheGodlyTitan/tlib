from __future__ import annotations
from typing import TYPE_CHECKING, cast
from collections.abc import AsyncIterator
from functools import update_wrapper
from types import MethodType

from endpoint.errors import ResponseDecodingError
from endpoint.messages import AsyncStream
from endpoint.engine import run_async

from .results import process_response
from .described import DescribedWalk
from .pages import page_calls, page_items

if TYPE_CHECKING:
    from collections.abc import Generator
    from typing import Any
    from endpoint.engine import (
        Runtime,
        Reply,
        Call,
    )
    from endpoint.components import AsyncComponent
    from .async_paged_call import AsyncPagedCall
    from .base import BaseOperation
    from .format import Format
    from .plan import RequestPlan


__all__ = (
    "AsyncCaller",
)


class AsyncCaller[**P, T]:
    """Runs one operation from one awaited component."""

    def __init__(
        self,
        op:  BaseOperation[Any, P, T],
        obj: AsyncComponent,
    ) -> None:
        self.op  = op
        self.obj = obj

    def bound_call(self) -> AsyncPagedCall[P, T]:
        """Return the bound call, with its walks and formats."""

        async def call(*args: P.args, **kwargs: P.kwargs) -> T:
            decoded = await self.send(*self.op.prepare(self.obj, args, kwargs))
            return cast("T", self.op.open_result(decoded))

        # Bound, so the signature it reports leaves `self` out.
        update_wrapper(call, MethodType(self.op.fn, self.obj))
        # One the declaration set on itself was copied, and still has `self`.
        call.__dict__.pop("__signature__", None)
        pages = DescribedWalk(self.walk, call, AsyncIterator)
        items = DescribedWalk(self.walk_items, call, AsyncIterator, by_item=True)
        setattr(call, "pages", pages)
        setattr(call, "items", items)
        setattr(call, "using", self.using)
        return cast("AsyncPagedCall[P, T]", call)

    async def send(self, plan: RequestPlan, runtime: Runtime, sent: Call) -> Any:
        """Return one prepared call's body, decoded and not unwrapped."""
        reply: Reply = await run_async(runtime, sent)
        try:
            return process_response(plan, runtime, reply)
        except ResponseDecodingError:
            if isinstance(reply, AsyncStream):
                await reply.close()
            raise

    def using(self, form: Format[Any]) -> AsyncPagedCall[P, Any]:
        """Return the bound call answering in one format."""
        return AsyncCaller(self.op.in_format(form), self.obj).bound_call()

    def walk(self, *args: P.args, **kwargs: P.kwargs) -> AsyncIterator[T]:
        """Return an iterator over every page, its arguments checked now."""
        calls = page_calls(self.op, self.obj, args, kwargs)
        return self.send_pages(calls, next(calls))

    def walk_items(self, *args: P.args, **kwargs: P.kwargs) -> AsyncIterator[Any]:
        """Return an iterator over the items of every page."""
        pages = self.walk(*args, **kwargs)
        return (item async for page in pages for item in page_items(page))

    async def send_pages(
        self,
        calls:    Generator[tuple[RequestPlan, Runtime, Call], Any, None],
        prepared: tuple[RequestPlan, Runtime, Call],
    ) -> AsyncIterator[T]:
        """Yield the page each call returns, until `calls` ends."""
        while True:
            page = await self.send(*prepared)
            yield self.op.open_result(page)
            try:
                prepared = calls.send(page)
            except StopIteration:
                return
