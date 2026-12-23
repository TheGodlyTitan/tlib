# Getting started

Endpoint turns a declared Python signature into an HTTP call. You write
the shape of an API; it builds, sends and decodes the requests.

## Install

Endpoint is not published yet. From a clone of the workspace:

```bash
pip install -e "./endpoint[pydantic]"
```

It needs Python 3.12 or later. `httpx2` is the only required dependency;
`pydantic` and `msgspec` are optional extras.

## Your first client

```python
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Annotated

from endpoint import (
    Client, Namespace, Query, namespace, operation,
)


@dataclass
class Post:
    id:      int
    title:   str
    user_id: int = field(metadata={"alias": "userId"})


class Posts(Namespace[Post]):
    PATH = "/posts"

    @operation.get("/")
    def list(
        self, user_id: Annotated[int | None, Query("userId")] = None,
    ) -> list[Post]: ...

    @operation.get("/{post_id}")
    def retrieve(self, post_id: int) -> Post: ...


class Blog(Client):
    HOST = "https://jsonplaceholder.typicode.com"

    @namespace()
    def posts(self) -> Posts: ...


with Blog() as api:
    post = api.posts.retrieve(1)        # Post
    mine = api.posts.list(user_id=1)    # list[Post]
```

Keep the `__future__` import wherever an operation is named `list`. Without
it, a later `list[Post]` in the class means the operation.

The method bodies are `...` and never run. The path fills `post_id`, the
marker names the query parameter, and the return annotation chooses the
model.

Dataclasses, `TypedDict` types and containers work as they are. For
Pydantic or msgspec models, set `ADAPTER` on the client; a client without
one raises an error naming the adapter it needs.

## Testing it

```python
from endpoint.testing import MockTransport, Route

transport = MockTransport([
    Route.json("GET", "/posts/1", {"id": 1, "title": "Hi", "userId": 7}),
])
assert Blog(transport=transport).posts.retrieve(1).user_id == 7
assert transport.last.path == "/posts/1"
```

## Where next

| To | Read |
|---|---|
| Configure hosts, headers, timeouts and hooks | [Clients](guides/clients.md) |
| Nest and bind resources | [Namespaces and resources](guides/components.md) |
| Declare parameters and bodies | [Operations](operations.md) |
| Choose a model library | [Models and formats](guides/models.md) |
| See a complete client | [the examples](../examples/) |
