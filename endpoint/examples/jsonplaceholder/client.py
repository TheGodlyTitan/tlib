"""JSONPlaceholder client and resource mounts."""
from endpoint import Client, StdlibAdapter, mount

from .posts import Posts
from .comments import Comments
from .albums import Albums
from .photos import Photos
from .todos import Todos
from .users import Users


class JSONPlaceholder(Client):
    """Unauthenticated client for the public fake REST API."""

    HOST    = "https://jsonplaceholder.typicode.com"
    ADAPTER = StdlibAdapter

    @mount()
    def posts(self) -> Posts: ...

    @mount()
    def comments(self) -> Comments: ...

    @mount()
    def albums(self) -> Albums: ...

    @mount()
    def photos(self) -> Photos: ...

    @mount()
    def todos(self) -> Todos: ...

    @mount()
    def users(self) -> Users: ...
