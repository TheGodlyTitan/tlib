"""JSONPlaceholder client and namespace mounts."""
from endpoint import Client, namespace

from .posts import Posts
from .collection import Collection as Collection
from .comments import Comments
from .albums import Albums
from .photos import Photos
from .todos import Todos
from .users import Users


class JSONPlaceholder(Client):
    """Unauthenticated client for the public fake REST API."""

    HOST = "https://jsonplaceholder.typicode.com"

    @namespace()
    def posts(self) -> Posts: ...

    @namespace()
    def comments(self) -> Comments: ...

    @namespace()
    def albums(self) -> Albums: ...

    @namespace()
    def photos(self) -> Photos: ...

    @namespace()
    def todos(self) -> Todos: ...

    @namespace()
    def users(self) -> Users: ...
