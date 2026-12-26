"""What each documentation page takes for granted before its samples.

A page names models and helpers it does not show. They are defined here, as
plainly as the samples need, so that `test_samples` can run every one.
"""
from __future__ import annotations


__all__ = (
    "COMMON",
    "PAGES",
)


COMMON = """
from __future__ import annotations
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from operator import attrgetter
from typing import Annotated, Any
import asyncio
import io

import httpx2

from endpoint import *
from endpoint.testing import *


def answer(request):
    return Response(200, {}, b"{}", request=request)


@dataclass
class Model:
    id: Any = None


token = key = user = password = "made-up"
"""
"""Names every page may use."""

SERVERS = """
from enum import Enum

class ServerStatus(Enum):
    ONLINE = "online"

@dataclass
class Server(Model):
    status: ServerStatus | None = None

class ServerJob(Model): ...
class World(Model): ...
class ServerNotFoundError(NotFoundError): ...
class ServerConflictError(ConflictError): ...
class AsyncWorldsShown(AsyncResource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...

class WorldsShown(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...

    @operation.get("/{world_id}/export")
    def export(self, server_id: str, world_id: str) -> Stream: ...

class AsyncServersShown(AsyncResource[Server]):
    PATH = "/servers"

    @mount()
    def worlds(self) -> AsyncWorldsShown: ...

class ServersShown(Resource[Server]):
    PATH = "/servers"

    @mount()
    def worlds(self) -> WorldsShown: ...

class Minecraft(Client):
    @mount()
    def servers(self) -> ServersShown: ...

    @mount()
    def worlds(self) -> Records[World]: ...

class AsyncMinecraft(AsyncClient):
    @mount()
    def servers(self) -> AsyncServersShown: ...

def build_transport(is_async):
    return (AsyncMockTransport if is_async else MockTransport)(fallback=answer)
"""

PAGES: dict[str, str] = {
    "README.md": SERVERS + """
class Page[T](Model): ...

class PydanticAdapter(StdlibAdapter): ...
""",
    "docs/execution.md": SERVERS + """
class AsyncOrders(AsyncResource[Model]):
    @operation.get("/")
    def list(self) -> Model: ...
""",
    "docs/getting-started.md": """
def answer(request):
    post = b'{"id": 1, "title": "a", "userId": 1}'
    whole = request.url.endswith("/1")
    return Response(200, {}, post if whole else b"[" + post + b"]")
""",
    "docs/observers.md": """
CAP = 5

class BudgetExceeded(Exception): ...

class meter:
    spent = 0

class Scrydex(Client): ...

class Congress(Client):
    def __init__(self, api_key, **options):
        super().__init__(auth=ApiKeyAuth(api_key), **options)

class Corvid(Client): ...
class AsyncCorvid(AsyncClient): ...

class metrics:
    observe = print
""",
    "docs/operations.md": SERVERS + """
from typing import Generic, TypeVar

T = TypeVar("T")
class BillPage(Model): ...
class Card(Model): ...

@dataclass
class Record(Generic[T]):
    data: T

client = AsyncMinecraft()
transport = client.transport
""",
    "docs/guides/authentication.md": """
import time

def sign(request, secret):
    return "signature"
""",
    "docs/guides/clients.md": """
class PydanticAdapter(StdlibAdapter): ...
class ApiKeyError(ForbiddenError): ...
class Item(Model): ...

@dataclass
class Page:
    next_url: str = "https://api.test/items?page=2"

class Bills(AsyncResource[Model]):
    @operation.get("/")
    def list(self) -> Model: ...

class Account(Model): ...
class Corvid(Client): ...

api  = Client()
page = Page()
""",
    "docs/guides/components.md": SERVERS + """
class Page[T](Model): ...
class ActionsPage(Model): ...
class Asset(Model): ...
class Bill(Model): ...

class Listing[T](Resource[T]):
    @operation.get("/")
    def list(self) -> T: ...

class HouseBills(Resource[Bill]):
    @operation.get("/{number}")
    def retrieve(self, number: int) -> Bill: ...

class Shown(Minecraft):
    @mount(path="/bill/{congress}/{bill_type}", congress=119, bill_type="hr")
    def house_bills(self) -> HouseBills: ...

    @mount()
    def worlds(self) -> Worlds: ...

api = Shown()
""",
    "docs/guides/errors.md": """
class Post(Model): ...
class Server(Model): ...

class Posts(Resource[Post]):
    PATH = "/posts"

    @operation.get("/{number}")
    def retrieve(self, number: int) -> Post: ...

class Mounted(Client):
    @mount()
    def posts(self) -> Posts: ...

blog = Mounted(transport=MockTransport([Route("GET", "/posts/9", 404)]))
""",
    "docs/guides/models.md": SERVERS + """
class AlertFeed(Model): ...
class AlertCollection(Model): ...
class Species(Model): ...

GEO_JSON = "application/geo+json"
file     = io.BytesIO()

class Linked:
    def __get__(self, owner, kind):
        link = {"name": "electric", "url": "https://api.test/species/1"}
        return StdlibAdapter().convert(link, Reference[Species])

class pikachu:
    species = Linked()

class Alerts(Resource[AlertCollection]):
    @operation.get("/", formats=(Format("application/atom+xml", AlertFeed),))
    def active(self, area: str) -> AlertCollection: ...

class Shown(Client):
    @mount()
    def alerts(self) -> Alerts: ...

    @mount(path="/servers")
    def worlds(self) -> ExportedWorlds: ...

class ExportedWorlds(Resource[World]):
    @operation.get("/{server_id}/{world_id}")
    def export(self, server_id: str, world_id: str) -> Stream: ...

    @operation.get("/{server_id}/events")
    def watch(self, server_id: str) -> Stream: ...

handle = print
api    = Shown()
""",
    "docs/guides/pagination.md": """
class Post(Model): ...

@dataclass
class PostPage:
    posts: list[Post] = field(default_factory=list)
    next:  str | None = None

    @property
    def items(self) -> list[Post]:
        return self.posts

@dataclass
class Observations:
    offset: int
    limit:  int
    count:  int

class Posts(Resource[Post]):
    @operation.get("/", next_page=lambda page, sent: None)
    def list(self, limit: int = 20) -> PostPage: ...

@dataclass
class Found:
    next_token: str | None = None

class Search(Resource[Found]):
    @operation.get("/search")
    def start(self, query: str) -> Found: ...

    @operation.get("/more")
    def resume(self, token: str) -> Found: ...

class Shown(Client):
    @mount()
    def posts(self) -> Posts: ...

    @mount()
    def search(self) -> Search: ...

api   = Shown()
query = "made-up"
""",
    "docs/guides/reliability.md": """
@dataclass
class CreateCustomer:
    email: str

class Customers(Resource[Model]):
    @operation.post("/customers")
    def create(
        self, body: CreateCustomer, options: RequestOptions | None = None,
    ) -> Model: ...

class Shown(Client):
    IDEMPOTENCY_HEADER = "Idempotency-Key"

    @mount()
    def customers(self) -> Customers: ...

api = Shown()
""",
    "docs/guides/testing.md": """
import json
import re

def open(name, encoding):
    return io.StringIO('{"paths": {"/items/{id}": {"get": {}, "summary": ""}}}')

class Item(Model): ...

class Items(Resource[Item]):
    PATH = "/items"

    @operation.get("/{number}")
    def retrieve(self, number: int) -> Item: ...

class MyClient(Client):
    @mount()
    def items(self) -> Items: ...

ROUTES = [Route.json("GET", "/items/1", {"id": "1"})]
CALLS  = [lambda api: api.items.retrieve(1)]
""",
}
"""Each page with a sample, and what its own samples need."""
