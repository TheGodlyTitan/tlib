"""Getting answers: from a stored body if one will do, else from the API."""
from .fetcher import *
from .page import *
from .page_walk import *
from .progress import *


__all__ = (
    "Fetcher",
    "Page",
    "PageWalk",
    "PAGE_SIZE",
    "is_page",
    "Progress",
)
