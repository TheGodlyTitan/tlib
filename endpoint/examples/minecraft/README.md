# Minecraft

A client for a **fictional** game-server API: servers, worlds, players, accounts and
a catalog of items. `Minecraft` is blocking and `AsyncMinecraft` is awaited, with the
same operations.

The API does not exist, and nothing here is affiliated with Minecraft. Never send
requests to its host, `https://api.minecraft.com/v1`. The package includes mock
answers to use instead.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[pydantic]"
PYTHONPATH=endpoint/examples python your_script.py
```

## Usage

This runs as it is, against the included answers:

```python
from pathlib import Path

from endpoint import BearerAuth
from endpoint.testing import from_manifest
from minecraft import Minecraft, ServerStatus
import minecraft

root      = Path(minecraft.__file__).parent
transport = from_manifest(
    root / "mock_data" / "manifest.json", base_path="/v1", fixture_root=root,
)

with Minecraft(auth=BearerAuth("dummy"), transport=transport) as mc:
    page = mc.servers.list(status=ServerStatus.ONLINE, limit=1)
    print(page.data[0].name)

    world = mc.servers.worlds.retrieve("srv_001", "wld_001")
    print(world.name)
```

The awaited client works the same way:

```python
from minecraft import AsyncMinecraft

async with AsyncMinecraft(auth=BearerAuth(token)) as mc:
    async for page in mc.servers.list.pages():
        print(len(page))

    async with await mc.servers.worlds.export("srv_001", "wld_001") as stream:
        async for chunk in stream:
            file.write(chunk)
```

To work inside one server, bind it once and name the other arguments:

```python
worlds = mc.servers.worlds.bind(server_id="srv_001")
world  = await worlds.retrieve(world_id="wld_001")
```

This runs, but a type checker still asks for `server_id`.

## Operations

| Namespace | Calls |
|---|---|
| `servers` | `list`, `retrieve`, `create`, `update`, `delete`, `start`, `stop`, `restart`, `upload_icon`, `logs` |
| `servers.worlds` | `list`, `retrieve`, `create`, `delete`, `download`, `export` |
| `servers.players` | `list`, `retrieve`, `ban`, `unban` |
| `servers.settings` | `retrieve`, `update` |
| `servers.statistics` | `retrieve` |
| `players` | `list`, `retrieve` |
| `players.inventory` | `retrieve`, `slot`, `replace` |
| `accounts` | `list`, `current`, `retrieve` |
| `catalog` | `items`, `item` |

The client covers 32 of the API's 52 routes. The
[manifest](mock_data/manifest.json) lists them all, with each one's path,
authentication, status and example answer.

## Behaviour

- **Authentication.** A bearer token. The catalog, and listing or retrieving servers,
  need none.
- **Paging.** A listing returns a `Page`, with the records in `data` and an opaque
  cursor. `limit` is 20 by default and 100 at most. `.pages(...)` yields every page.
- **Identifiers** are text with a prefix, such as `srv_001`, `wld_001`, `plr_001` and
  `acc_001`. Catalog ones are namespaced, as in `minecraft:apple`.
- **World archives** are ZIP files. `download` returns the bytes, and `export` a
  stream for one too large to hold.
- **Server actions.** `start`, `stop` and `restart` return a job as soon as they are
  accepted. The API offers no way to poll it. `restart` is never retried.

## Errors

Every failure the API answers with is a `MinecraftError`, and also Endpoint's
exception for its status. `code` and `request_id` are the API's own.

| Exception | Status | When |
|---|---|---|
| `ServerNotFoundError` | 404 | Under `servers` |
| `WorldNotFoundError` | 404 | Under `servers.worlds` |
| `ServerConflictError` | 409 | The server is already in that state |
| `InventorySlotOccupiedError` | 409 | The slot already holds an item |

## Mock data

`mock_data/` holds an answer for every route:

| Path | Holds |
|---|---|
| `manifest.json` | Every route, with its example request and answer |
| `dataset.json` | The records the answers are drawn from |
| `requests/`, `responses/` | JSON bodies |
| `errors/` | One error body per failure status |
| `binary/` | A small PNG icon and a ZIP world archive |

Each answer stands alone. Creating a server does not add it to the next listing.

## Development

`client.py` is generated from `aio.py` by `python -m endpoint.twin`. Edit `aio.py`.

```bash
pytest examples/minecraft/tests           # from endpoint/, no network
```
