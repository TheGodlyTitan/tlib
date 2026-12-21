"""JSONPlaceholder photos declarations."""
from typing import Annotated, Any, List

from endpoint import OpMethod, Query, operation

from .collection import Collection


class Photos(Collection):
    PATH = "/photos"

    @operation(OpMethod.GET, "/")
    def list(
        self, album_id: Annotated[int | None, Query(alias="albumId")] = None,
    ) -> List[dict[str, Any]]: ...
