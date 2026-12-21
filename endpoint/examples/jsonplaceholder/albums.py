"""JSONPlaceholder albums declarations."""
from typing import Annotated, Any, List

from endpoint import OpMethod, Query, operation

from .collection import Collection


class Albums(Collection):
    PATH = "/albums"

    @operation(OpMethod.GET, "/")
    def list(
        self, user_id: Annotated[int | None, Query(alias="userId")] = None,
    ) -> List[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/{album_id}/photos")
    def photos(self, album_id: int) -> List[dict[str, Any]]: ...
