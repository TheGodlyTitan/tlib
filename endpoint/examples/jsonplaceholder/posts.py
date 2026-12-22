"""JSONPlaceholder posts declarations, modelled with dataclasses."""
from typing import Annotated, List

from endpoint import Query, operation

from .collection import Collection
from .models import Comment, CreatePost, Post, UpdatePost


class Posts(Collection[Post, CreatePost, UpdatePost]):
    """Posts, and the comments beneath one."""

    PATH = "/posts"

    @operation.get("/")
    def list(
        self, user_id: Annotated[int | None, Query(alias="userId")] = None,
    ) -> List[Post]: ...

    @operation.get("/{post_id}/comments")
    def comments(self, post_id: int) -> List[Comment]: ...
