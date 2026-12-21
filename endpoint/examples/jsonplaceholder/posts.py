"""JSONPlaceholder posts declarations."""
from typing import Annotated, Any, List

from endpoint import Body, Namespace, OpMethod, Query, operation


class Posts(Namespace[dict[str, Any]]):
    PATH = "/posts"

    @operation(OpMethod.GET, "/")
    def list(
        self, user_id: Annotated[int | None, Query(alias="userId")] = None,
    ) -> List[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/{post_id}")
    def retrieve(self, post_id: int) -> dict[str, Any]: ...

    @operation(OpMethod.GET, "/{post_id}/comments")
    def comments(self, post_id: int) -> List[dict[str, Any]]: ...

    @operation(OpMethod.POST, "/", status=201)
    def create(self, body: Annotated[dict[str, Any], Body()]) -> dict[str, Any]: ...

    @operation(OpMethod.PUT, "/{post_id}")
    def update(
        self, post_id: int, body: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]: ...

    @operation(OpMethod.PATCH, "/{post_id}")
    def patch(
        self, post_id: int, body: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]: ...

    @operation(OpMethod.DELETE, "/{post_id}")
    def delete(self, post_id: int) -> dict[str, Any]: ...
