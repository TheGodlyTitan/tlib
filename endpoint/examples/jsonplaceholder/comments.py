"""JSONPlaceholder comments declarations, modelled with dataclasses."""
from typing import Annotated, List

from endpoint import Query, operation

from .collection import Collection, Row
from .models import Comment, CreateComment


class Comments(Collection[Comment, CreateComment, Row]):
    """Comments, whichever post they are on."""

    PATH = "/comments"

    @operation.get("/")
    def list(
        self, post_id: Annotated[int | None, Query(alias="postId")] = None,
    ) -> List[Comment]: ...
