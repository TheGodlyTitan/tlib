"""JSONPlaceholder users declarations."""
from typing import Any, List

from endpoint import OpMethod, operation

from .collection import Collection


class Users(Collection):
    PATH = "/users"

    @operation(OpMethod.GET, "/")
    def list(self) -> List[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/{user_id}/posts")
    def posts(self, user_id: int) -> List[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/{user_id}/albums")
    def albums(self, user_id: int) -> List[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/{user_id}/todos")
    def todos(self, user_id: int) -> List[dict[str, Any]]: ...
