"""JSONPlaceholder reference example."""
from .client import JSONPlaceholder
from .models import CreateComment, CreatePost, UpdatePost, Comment, Post

__all__ = (
    "JSONPlaceholder",
    "CreateComment",
    "CreatePost",
    "UpdatePost",
    "Comment",
    "Post",
)
