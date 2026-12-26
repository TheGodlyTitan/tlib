"""What a game serves: storage first, and the API for what it lacks."""
from .resource import *
from .cards import *
from .expansions import *
from .products import *
from .namespace import *


__all__ = (
    "Resource",
    "CardsResource",
    "ExpansionsResource",
    "ProductsResource",
    "Namespace",
)
