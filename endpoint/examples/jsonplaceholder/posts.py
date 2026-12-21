"""JSONPlaceholder posts declarations, modelled with dataclasses."""
from typing import Annotated, List

from endpoint import Namespace, OpMethod, Query, operation

from .models import Comment, CreatePost, Post, UpdatePost


class Posts(Namespace[Post]):
    """Posts, and the comments beneath one."""

    PATH = "/posts"

    @operation(OpMethod.GET, "/")
    def list(
        self, user_id: Annotated[int | None, Query(alias="userId")] = None,
    ) -> List[Post]: ...

    @operation(OpMethod.GET, "/{post_id}")
    def retrieve(self, post_id: int) -> Post: ...

    @operation(OpMethod.GET, "/{post_id}/comments")
    def comments(self, post_id: int) -> List[Comment]: ...

    @operation(OpMethod.POST, "/", status=201)
    def create(self, body: CreatePost) -> Post: ...

    @operation(OpMethod.PUT, "/{post_id}")
    def replace(self, post_id: int, body: CreatePost) -> Post: ...

    @operation(OpMethod.PATCH, "/{post_id}")
    def update(self, post_id: int, body: UpdatePost) -> Post: ...

    @operation(OpMethod.DELETE, "/{post_id}")
    def delete(self, post_id: int) -> None: ...
