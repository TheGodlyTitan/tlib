"""JSONPlaceholder collection declarations."""
from typing import Annotated, Any, List

from endpoint import Body, Namespace, OpMethod, operation


class Collection(Namespace[dict[str, Any]]):
    """CRUD operations shared by JSONPlaceholder collections."""

    @operation(OpMethod.GET, "/")
    def list(self) -> List[dict[str, Any]]: ...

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
