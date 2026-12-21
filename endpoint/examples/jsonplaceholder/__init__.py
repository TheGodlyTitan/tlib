"""JSONPlaceholder reference example."""
from .client import JSONPlaceholder
from .models import CreatePost, UpdatePost, Comment, Post

__all__ = ("JSONPlaceholder", "CreatePost", "UpdatePost", "Comment", "Post")
