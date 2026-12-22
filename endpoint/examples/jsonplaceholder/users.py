"""JSONPlaceholder users declarations."""
from typing import List

from endpoint import operation

from .collection import Collection, Row
from .models import Post


class Users(Collection[Row, Row, Row]):
    PATH = "/users"

    @operation.get("/")
    def list(self) -> List[Row]: ...

    @operation.get("/{user_id}/posts")
    def posts(self, user_id: int) -> List[Post]: ...

    @operation.get("/{user_id}/albums")
    def albums(self, user_id: int) -> List[Row]: ...

    @operation.get("/{user_id}/todos")
    def todos(self, user_id: int) -> List[Row]: ...
