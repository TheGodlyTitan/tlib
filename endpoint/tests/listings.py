"""Declares one listing per paging scheme, and the two ways to read one.

``test_pages.py`` reads this module as written and as `endpoint.twin`
rewrites it, so every scheme is tested awaited and blocking.
"""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
    operation,
    AsyncNamespace,
    RequestOptions,
    AsyncResource,
    NotFoundError,
    AsyncClient,
    Response,
    namespace,
    OpMethod,
    resource,
    Header,
)


def following(page: dict[str, Any]) -> Any:
    """Return a page's link, or raise what an SDK would for an error page."""
    if page.get("error"):
        raise NotFoundError("no such page", Response(404))
    return page["next"]


class ItemNotFound(NotFoundError):
    """Raised by one component alone, to tell its errors from others."""


class AsyncParts(AsyncResource[dict]):
    """A listing beneath a bound parent, paged by a cursor."""

    @operation(
        OpMethod.GET,
        "/",
        next_page = lambda page, sent: (
            {"cursor": page["next"]} if page["next"] else None
        ),
    )
    async def list(
        self, item_id: int, cursor: str | None = None,
    ) -> dict[str, Any]: ...


class AsyncItems(AsyncNamespace[dict]):
    """One listing per paging scheme."""

    PATH   = "/items"
    ERRORS = {404: ItemNotFound}

    @operation(
        OpMethod.GET,
        "/",
        next_page = lambda page, sent: (
            {"page": sent["page"] + 1} if page else None
        ),
    )
    async def counted(self, kind: str, page: int = 1) -> list[int]: ...

    @operation(
        OpMethod.POST,
        "/search",
        next_page = lambda page, sent: (
            {"body": {**sent["body"], "cursor": page["next"]}}
            if page["next"] else None
        ),
    )
    async def search(
        self,
        body:    dict[str, Any],
        options: RequestOptions | None = None,
    ) -> dict[str, Any]: ...

    @operation(
        OpMethod.GET, "/linked", next_page=lambda page, sent: following(page),
    )
    async def linked(
        self,
        kind:    str                             = "a",
        trace:   Annotated[str | None, Header()] = None,
        options: RequestOptions | None           = None,
    ) -> dict[str, Any]: ...

    @operation(
        OpMethod.POST, "/export", next_page=lambda page, sent: page["next"],
    )
    async def export(self, body: dict[str, Any]) -> dict[str, Any]: ...

    @operation(
        OpMethod.GET,
        "/endless",
        next_page  = lambda page, sent: {"page": sent["page"] + 1},
        page_limit = 3,
    )
    async def endless(self, page: int = 1) -> dict[str, Any]: ...

    @operation(OpMethod.GET, "/{item_id}")
    async def get(self, item_id: int) -> dict[str, Any]: ...

    @resource(path="/{item_id}/parts")
    def parts(self) -> AsyncParts: ...


class AsyncApi(AsyncClient):
    """The client holding every listing."""

    HOST               = "https://api.test"
    IDEMPOTENCY_HEADER = "Idempotency-Key"

    @namespace()
    def items(self) -> AsyncItems: ...


async def read_all(listing: Any, seen: list[Any], *args: Any, **kw: Any) -> None:
    """Add each page of a walk to `seen`, so a failure keeps the first ones."""
    async for page in listing.pages(*args, **kw):
        seen.append(page)


async def count_all(listing: Any, *args: Any, **kw: Any) -> int:
    """Return how many pages a walk yields, read by a comprehension."""
    return len([page async for page in listing.pages(*args, **kw)])
