# Minecraft — Example specification

A fictional game-server API, invented so the framework's shape could be designed before a real API constrained it. [API.md](API.md) is the complete route table; the client covers the routes that differ in kind.

| | |
|---|---|
| Host | `https://api.minecraft.com/v1` (fictional; never send to it) |
| Authentication | Bearer token; public listings need none |

## Structure

```text
Minecraft
├── servers         list, pages, retrieve, create, update, delete,
│   │               start, stop, restart, upload_icon, logs
│   ├── worlds      list, create, retrieve, delete, download, export
│   ├── players     list, retrieve, ban, unban
│   ├── settings    retrieve, update
│   └── statistics  retrieve
├── players         list, retrieve
│   └── inventory   retrieve, slot, replace
├── accounts        list, current, retrieve
└── catalog         items, item
```

## Contracts

- Listings return `Page[T]` with an opaque `next_cursor`.
- World archives are ZIP files, held (`download`) or streamed (`export`).
- Icons and archives are uploaded as multipart.
- Errors are JSON objects mapped to one exception per resource.

## Usage

```python
async with AsyncMinecraft(auth=BearerAuth(token)) as mc:
    worlds = mc.servers.worlds.bind(server_id="srv_001")
    world  = await worlds.retrieve(world_id="wld_001")
    async with await worlds.export(world_id="wld_001") as stream:
        async for chunk in stream:
            file.write(chunk)
    async for page in mc.servers.pages():
        print(len(page))
```

## Concepts explored

Component hierarchy, partial binding, generic models, actions, structured
errors, cursor pagination, streams and multipart.

## Tests

`tests/test_minecraft.py`, over the fixtures in `mock_data/`.
