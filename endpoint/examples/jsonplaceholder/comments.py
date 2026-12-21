"""JSONPlaceholder comments declarations."""
from typing import Annotated, Any, List

from endpoint import OpMethod, Query, operation

from .collection import Collection


class Comments(Collection):
    PATH = "/comments"

    @operation(OpMethod.GET, "/")
    def list(
        self, post_id: Annotated[int | None, Query(alias="postId")] = None,
    ) -> List[dict[str, Any]]: ...
