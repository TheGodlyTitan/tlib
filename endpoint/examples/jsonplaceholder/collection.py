"""JSONPlaceholder collection declarations."""
from typing import Annotated, Any

from endpoint import Body, Namespace, OpMethod, operation


class Collection(Namespace[dict[str, Any]]):
    """Operations every collection shares, answering in dictionaries.

    ``list`` is absent because each collection filters by a different
    parameter, and an override may not change a signature.
    """

    @operation(OpMethod.GET, "/{item_id}")
    def retrieve(self, item_id: int) -> dict[str, Any]: ...

    @operation(OpMethod.POST, "/", status=201)
    def create(self, body: Annotated[dict[str, Any], Body()]) -> dict[str, Any]: ...

    @operation(OpMethod.PUT, "/{item_id}")
    def update(
        self, item_id: int, body: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]: ...

    @operation(OpMethod.PATCH, "/{item_id}")
    def patch(
        self, item_id: int, body: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]: ...

    @operation(OpMethod.DELETE, "/{item_id}")
    def delete(self, item_id: int) -> dict[str, Any]: ...
