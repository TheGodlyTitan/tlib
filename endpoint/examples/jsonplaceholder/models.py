"""Holds the post models, as standard-library dataclasses."""
from __future__ import annotations
from dataclasses import dataclass, field


__all__ = (
    "CreateComment",
    "CreatePost",
    "UpdatePost",
    "Comment",
    "Post",
)


@dataclass
class Post:
    """One post."""

    id:      int
    title:   str
    body:    str
    user_id: int = field(metadata={"alias": "userId"})


@dataclass
class CreatePost:
    """A post to create."""

    title:   str
    body:    str
    user_id: int = field(metadata={"alias": "userId"})


@dataclass
class UpdatePost:
    """The fields of a post to change. One left `None` is not sent.

    So this cannot set a field to null. An API whose fields may be null
    needs a dictionary body, which sends every key it holds.
    """

    title: str | None = None
    body:  str | None = None


@dataclass
class Comment:
    """One comment on a post."""

    id:      int
    name:    str
    email:   str
    body:    str
    post_id: int = field(metadata={"alias": "postId"})


@dataclass
class CreateComment:
    """A comment to create."""

    name:    str
    email:   str
    body:    str
    post_id: int = field(metadata={"alias": "postId"})
