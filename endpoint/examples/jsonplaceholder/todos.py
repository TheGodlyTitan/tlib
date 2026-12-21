"""JSONPlaceholder todos declarations."""
from typing import Annotated, Any, List

from endpoint import OpMethod, Query, operation

from .collection import Collection


class Todos(Collection):
    PATH = "/todos"

    @operation(OpMethod.GET, "/")
    def list(
        self,
        user_id:   Annotated[int | None, Query("userId")] = None,
        completed: Annotated[bool | None, Query()]        = None,
    ) -> List[dict[str, Any]]: ...
