"""JSONPlaceholder todos declarations."""
from typing import Annotated, List

from endpoint import Query, operation

from .collection import Collection, Row


class Todos(Collection[Row, Row, Row]):
    PATH = "/todos"

    @operation.get("/")
    def list(
        self,
        user_id:   Annotated[int | None, Query("userId")] = None,
        completed: Annotated[bool | None, Query()]        = None,
    ) -> List[Row]: ...
