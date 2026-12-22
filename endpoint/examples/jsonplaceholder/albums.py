"""JSONPlaceholder albums declarations."""
from typing import Annotated, List

from endpoint import Query, operation

from .collection import Collection, Row


class Albums(Collection[Row, Row, Row]):
    PATH = "/albums"

    @operation.get("/")
    def list(
        self, user_id: Annotated[int | None, Query(alias="userId")] = None,
    ) -> List[Row]: ...

    @operation.get("/{album_id}/photos")
    def photos(self, album_id: int) -> List[Row]: ...
