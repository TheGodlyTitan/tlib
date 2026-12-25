from __future__ import annotations
from typing import Annotated

from endpoint import AsyncResource, operation, Query, Response

from .request import ApiRequest, path_of


__all__ = (
    "PagesAPI",
    "RecordsAPI",
)


# GAP-02, GAP-03: operations answer with the raw `Response` instead of a model.
# A typed page would lose a paid body when one record in it does not validate.


class PagesAPI(AsyncResource[Response]):
    """One collection, read a page at a time."""

    @operation.get("/")
    def page(
        self,
        page:      Annotated[int, Query()],
        page_size: Annotated[int, Query()],
        q:         Annotated[str | None, Query()]          = None,
        include:   Annotated[str | None, Query()]          = None,
        order_by:  Annotated[str | None, Query("orderBy")] = None,
    ) -> Response: ...

    def page_request(
        self,
        page:      int,
        page_size: int,
        q:         str | None = None,
        include:   str | None = None,
        order_by:  str | None = None,
    ) -> ApiRequest:
        """Return the unsent request for one page.

        Parameters
        ----------
        page
            Which page, counting from 1.
        page_size
            Records a full page holds.
        q
            A Scrydex query. `None` asks for the whole collection.
        """
        params = {
            "page":      page,
            "page_size": page_size,
            "q":         q,
            "include":   include,
            "orderBy":   order_by,
        }
        return ApiRequest.build(
            path_of(self, "/"),
            params,
            lambda: self.page(page, page_size, q, include, order_by),
        )


class RecordsAPI(PagesAPI):
    """A collection whose records can also be read one at a time."""

    @operation.get("/{record_id}")
    def record(
        self,
        record_id: str,
        include:   Annotated[str | None, Query()] = None,
    ) -> Response: ...

    def record_request(
        self,
        record_id: str,
        include:   str | None = None,
    ) -> ApiRequest:
        """Return the unsent request for one record."""
        return ApiRequest.build(
            path_of(self, "/{record_id}", record_id=record_id),
            {"include": include},
            lambda: self.record(record_id, include),
        )
