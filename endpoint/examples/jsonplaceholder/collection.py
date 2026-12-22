"""JSONPlaceholder collection declarations."""
from typing import Annotated, Any

from endpoint import Body, Namespace, operation


type Row = dict[str, Any]
"""A record left as the API sends it, for a collection with no model."""


class Collection[RecordT, NewT, ChangesT](Namespace[RecordT]):
    """Operations every collection shares, answering in its own model.

    A subclass names the record it returns, the body that creates or
    replaces one, and the body that changes one.

    ``list`` is absent because each collection filters by a different
    parameter, and an override may not change a signature.
    """

    @operation.get("/{item_id}")
    def retrieve(self, item_id: int) -> RecordT: ...

    @operation.post("/", status=201)
    def create(self, body: Annotated[NewT, Body()]) -> RecordT: ...

    @operation.put("/{item_id}")
    def replace(
        self, item_id: int, body: Annotated[NewT, Body()],
    ) -> RecordT: ...

    @operation.patch("/{item_id}")
    def update(
        self, item_id: int, body: Annotated[ChangesT, Body()],
    ) -> RecordT: ...

    @operation.delete("/{item_id}")
    def delete(self, item_id: int) -> None: ...
