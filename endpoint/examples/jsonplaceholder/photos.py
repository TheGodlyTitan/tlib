"""JSONPlaceholder photos declarations."""
from typing import Annotated, List

from endpoint import Query, operation

from .collection import Collection, Row


class Photos(Collection[Row, Row, Row]):
    PATH = "/photos"

    @operation.get("/")
    def list(
        self, album_id: Annotated[int | None, Query(alias="albumId")] = None,
    ) -> List[Row]: ...
