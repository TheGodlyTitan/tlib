# Minecraft — Fictional API Reference Package

A standalone, fictional REST API specification and mock-data package for developing and testing **Endpoint**, a Python API-client infrastructure library.

This is not an official Minecraft API or SDK. It does not communicate with Minecraft services. The host, routes, response schemas, accounts and servers are illustrative. Do not send real network requests to the example host.

## Base URL

```text
https://api.minecraft.com/v1
```

## API organization

```text
Minecraft API
├── Servers
│   ├── Players
│   ├── Worlds
│   ├── Settings
│   ├── Statistics
│   └── Logs
├── Accounts
│   ├── Profile
│   ├── Friends
│   └── Achievements
├── Players
│   ├── Inventory
│   ├── Statistics
│   └── Attributes
└── Catalog
    ├── Items
    ├── Blocks
    └── Entities
```

An account identifies a user. A player identifies a particular character's state within a server. A server owns worlds, and a player belongs to a single server and world. Catalog definitions are independent of player state.

## Package contents

```text
minecraft/
├── __init__.py
├── README.md
├── API.md
└── mock_data/
    ├── dataset.json
    ├── manifest.json
    ├── requests/
    ├── responses/
    ├── errors/
    └── binary/
        ├── server_icon.png
        └── world_download.zip
```

- [API.md](API.md): complete route table, status codes, authentication requirements and example request/response contracts.
- [dataset.json](mock_data/dataset.json): baseline mock entities with linked IDs, including three accounts, three servers, three players, three worlds, inventory slots and catalog definitions.
- [manifest.json](mock_data/manifest.json): machine-readable index of all operations. Each entry identifies method, path template, concrete example path, optional query parameters and request body, successful status and response fixture.
- `mock_data/requests/`: example JSON request bodies.
- `mock_data/responses/`: independently usable JSON response payloads for the operations that return JSON, including an additional pagination page.
- `mock_data/errors/`: structured error payloads for nine HTTP failure statuses.
- `mock_data/binary/`: a tiny generic PNG for a multipart upload and a ZIP file containing synthetic world metadata for a binary download. These contain no proprietary game assets or playable world data.

## Conventions

| Feature | Convention |
|---|---|
| API version | URL prefix `/v1` |
| Authentication | Bearer token on protected routes; use a dummy token in tests |
| Public data | Catalog and public server listings/details |
| Request body | JSON, or multipart for the server-icon upload |
| Response body | JSON, ZIP for the world download, absent for 204 |
| Identifiers | String IDs with prefixes, such as `srv_001`, `acc_001`, `plr_001`, `wld_001` |
| Inventory slot | Zero-based integer from 0 through capacity − 1 |
| Catalog identifiers | Namespaced strings, such as `minecraft:apple` |
| Pagination | Opaque cursor plus positive integer limit; default limit 20, maximum 100 |
| Filtering | Query parameters, e.g. `status`, `server_id`, `search` |
| Time | ISO 8601 UTC timestamps |
| Create | 201 Created |
| Accepted asynchronous action | 202 Accepted for server start/stop/restart; no job polling API is specified |
| Update/read | 200 OK |
| Delete | 204 No Content (no JSON body) |
| Errors | Structured JSON error envelope |
| Rate limits | 429 with Retry-After in seconds |

### Pagination

Collection responses use this envelope:

```json
{
  "data": [],
  "pagination": {
    "has_more": false,
    "next_cursor": null
  }
}
```

The server listing fixtures demonstrate a full two-page traversal, filtered to online public servers. The first page uses limit 1 and returns an opaque continuation token. Reuse the same filter and limit with that token to retrieve the second page. A null token ends the traversal.

### Error contract

All example errors include a code, message and request ID. Validation errors may carry field-level details. The manifest records relevant response headers, such as Retry-After and WWW-Authenticate, separately from the JSON body.

| HTTP status | Example code | Use |
|---|---|---|
| 400 | INVALID_REQUEST | Malformed request |
| 401 | UNAUTHENTICATED | Missing or invalid token |
| 403 | FORBIDDEN | Insufficient permission |
| 404 | SERVER_NOT_FOUND | Resource not found (server example) |
| 409 | SLOT_OCCUPIED | Conflicting operation |
| 422 | VALIDATION_FAILED | Invalid fields |
| 429 | RATE_LIMITED | Rate limiting |
| 500 | INTERNAL_ERROR | Unexpected server failure |
| 503 | SERVICE_UNAVAILABLE | Temporary server failure |

### Fixture semantics

The dataset is the initial state. Write-operation fixtures demonstrate expected results **independently** against that baseline and are not a chronological state history. Newly returned IDs therefore do not need to appear in the baseline. The unban example represents an independent scenario where a player was previously banned. Error fixtures are illustrative alternatives, not automatic responses. No permission engine, request routing, or mutation logic is implemented.

## Reading mock data in Python

From the directory containing the extracted `minecraft/` package:

```python
import json
from importlib.resources import files

root = files("minecraft")
manifest = json.loads((root / "mock_data" / "manifest.json").read_text(encoding="utf-8"))

operation = next(
    item for item in manifest["operations"]
    if item["operation_id"] == "get_server"
)
fixture = root.joinpath(operation["response"]["fixture"])
server = json.loads(fixture.read_text(encoding="utf-8"))

assert server["id"] == "srv_001"
print(server["name"])
```

For binary fixtures use `read_bytes()`; for a 204 response the fixture path is null. The package requires no third-party dependencies and makes no network calls. It is a source-tree reference package, not a published SDK.

## What this API helps exercise

| Endpoint capability | Reference API example |
|---|---|
| Client / namespace / resource composition | Servers, nested worlds, accounts, catalog |
| Path binding | Server IDs, player IDs, inventory slots |
| Query binding and pagination | Server listing with cursor and filters |
| Request and response model attachments | Server creation, inventory and settings |
| Generic response types | Page of servers or catalog items |
| Authentication and scoped configuration | Protected account/server operations vs public catalog |
| Action operations | Start, stop, restart, ban and unban |
| Error mapping | 404 and 422 structured errors |
| Retry behavior | 429/503 error examples |
| Void response processing | DELETE with 204 |
| Multipart and binary data | Icon upload and world download |

## Scope

This package intentionally contains **no Endpoint infrastructure**, client implementation, live server, mock HTTP transport, model classes or API execution logic. It is a stable set of contracts and sample data around which Endpoint can be designed. The API is fictional, and its names, conventions and example data can evolve with the framework.
