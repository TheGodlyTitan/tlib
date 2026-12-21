# Minecraft — Servers Namespace

> Fictional API used to explore Endpoint's architecture, component
> composition, operation declarations, and model attachments.

## Overview

The `Servers` namespace groups functionality related to Minecraft
server management. It demonstrates how a namespace can expose its
own operations while containing specialized child resources.

## API Configuration

| Property | Value |
| --- | --- |
| Host | `https://api.minecraft.com` |
| Namespace | `Servers` |
| Namespace Path | `/servers/v1` |
| Authentication | Bearer token, where required |

## Component Hierarchy

```text
Minecraft (Client)
└── Servers (Namespace)
    ├── list()
    ├── create()
    ├── retrieve()
    ├── update()
    ├── delete()
    ├── start()
    ├── stop()
    ├── restart()
    ├── Worlds (Resource)
    │   ├── list()
    │   ├── create()
    │   ├── retrieve()
    │   ├── update()
    │   ├── delete()
    │   └── download()
    ├── Players (Resource)
    │   ├── list()
    │   ├── retrieve()
    │   ├── remove()
    │   ├── ban()
    │   └── unban()
    ├── Settings (Resource)
    │   ├── retrieve()
    │   └── update()
    ├── Statistics (Resource)
    │   └── retrieve()
    ├── Logs (Resource)
    │   └── list()
    └── Icon (Resource)
        └── upload()
```

## Namespace

### Servers

**Path:** `/servers/v1`

**Primary Model:** `Server`

Provides operations for managing Minecraft servers and acts as the
parent component for server-specific resources.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `list()` | GET | `/` | `Page[Server]` | 200 |
| `create()` | POST | `/` | `Server` | 201 |
| `retrieve()` | GET | `/{server_id}` | `Server` | 200 |
| `update()` | PATCH | `/{server_id}` | `Server` | 200 |
| `delete()` | DELETE | `/{server_id}` | `None` | 204 |
| `start()` | POST | `/{server_id}/start` | `ServerJob` | 202 |
| `stop()` | POST | `/{server_id}/stop` | `ServerJob` | 202 |
| `restart()` | POST | `/{server_id}/restart` | `ServerJob` | 202 |

**Authentication:** Listing and retrieving public servers allow
unauthenticated access. Authenticated owners may also access their
private servers. All write operations require authentication.

## Resources

All resource paths are relative to the resolved namespace path.
Resources require a `server_id` to identify their parent server.

### Worlds

**Path:** `/{server_id}/worlds`

**Primary Model:** `World`

Provides operations for managing worlds belonging to a server.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `list()` | GET | `/` | `Page[World]` | 200 |
| `create()` | POST | `/` | `World` | 201 |
| `retrieve()` | GET | `/{world_id}` | `World` | 200 |
| `update()` | PATCH | `/{world_id}` | `World` | 200 |
| `delete()` | DELETE | `/{world_id}` | `None` | 204 |
| `download()` | GET | `/{world_id}/download` | `bytes` | 200 |

### Players

**Path:** `/{server_id}/players`

**Primary Model:** `Player`

Provides operations for retrieving and managing players associated
with a server.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `list()` | GET | `/` | `Page[Player]` | 200 |
| `retrieve()` | GET | `/{player_id}` | `Player` | 200 |
| `remove()` | DELETE | `/{player_id}` | `None` | 204 |
| `ban()` | POST | `/{player_id}/ban` | `PlayerBanStatus` | 200 |
| `unban()` | POST | `/{player_id}/unban` | `PlayerBanStatus` | 200 |

### Settings

**Path:** `/{server_id}/settings`

**Primary Model:** `ServerSettings`

Provides access to a server's configuration.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `retrieve()` | GET | `/` | `ServerSettings` | 200 |
| `update()` | PATCH | `/` | `ServerSettings` | 200 |

### Statistics

**Path:** `/{server_id}/statistics`

**Primary Model:** `ServerStatistics`

Provides access to server performance and activity statistics.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `retrieve()` | GET | `/` | `ServerStatistics` | 200 |

### Logs

**Path:** `/{server_id}/logs`

**Primary Model:** `LogEntry`

Provides paginated access to server logs.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `list()` | GET | `/` | `Page[LogEntry]` | 200 |

### Icon

**Path:** `/{server_id}/icon`

**Primary Model:** `ServerIcon`

Provides multipart upload functionality for server icons.

| Operation | Method | Relative Path | Response | Status |
| --- | --- | --- | --- | --- |
| `upload()` | POST | `/` | `ServerIcon` | 201 |

All child resource operations require authentication in this example.

## Models

### Namespace Models

| Model | Purpose |
| --- | --- |
| `Server` | Server representation |
| `CreateServer` | Server creation payload |
| `UpdateServer` | Partial server update payload |
| `ServerJob` | Accepted server lifecycle action |

### Resource Models

| Resource | Models |
| --- | --- |
| Worlds | `World`, `CreateWorld`, `UpdateWorld` |
| Players | `Player`, `BanPlayer`, `PlayerBanStatus` |
| Settings | `ServerSettings`, `UpdateServerSettings` |
| Statistics | `ServerStatistics` |
| Logs | `LogEntry` |
| Icon | `ServerIcon` |

### Shared Models

| Model | Purpose |
| --- | --- |
| `Page[T]` | Generic paginated collection |
| `Pagination` | Pagination metadata |
| `MinecraftErrorResponse` | Structured API error response |

## Error Handling

The namespace and its resources may extend Endpoint-native exceptions
with API-specific exceptions.

| Exception | Native Parent | Status |
| --- | --- | --- |
| `ServerNotFoundError` | `NotFoundError` | 404 |
| `ServerConflictError` | `ConflictError` | 409 |
| `WorldNotFoundError` | `NotFoundError` | 404 |
| `PlayerNotFoundError` | `NotFoundError` | 404 |
| `ServerPermissionError` | `ForbiddenError` | 403 |

Unmapped errors fall back to Endpoint's native exception handling.

## Usage

### Direct Namespace Operations

```python
minecraft.servers.list()

minecraft.servers.retrieve(server_id="srv_001")

minecraft.servers.start(server_id="srv_001")

minecraft.servers.delete(server_id="srv_001")
```

### Direct Resource Operations

```python
minecraft.servers.worlds.list(
    server_id="srv_001",
)

minecraft.servers.worlds.retrieve(
    server_id="srv_001",
    world_id="wld_001",
)

minecraft.servers.players.list(
    server_id="srv_001",
)

minecraft.servers.settings.retrieve(
    server_id="srv_001",
)
```

### Parameterized Namespace Binding

An alternative interface where shared path parameters are bound
once and inherited by descendant resources.

```python
server = minecraft.servers.bind(server_id="srv_001")

server.retrieve()
server.restart()

server.worlds.list()
server.worlds.retrieve("wld_001")

server.players.list()
server.players.ban("plr_001")

server.settings.retrieve()
server.statistics.retrieve()
server.logs.list()
server.icon.upload(file)
```

Binding must not perform a network request or mutate the original
namespace instance.

## Endpoint Development Concepts

This example serves as a reference for exploring the following
implementation concepts.

| Concept | Example |
| --- | --- |
| Namespace composition | Servers containing multiple resources |
| Direct namespace operations | Server creation and retrieval |
| Generic model attachment | `Namespace[Server]`, `Resource[World]` |
| Declarative operations | `@operation()` |
| Imperative operations | `self.execute()` |
| Relative path resolution | Namespace, resource, and operation paths |
| Parameter binding | `server_id`, `world_id`, `player_id` |
| Parameterized components | `servers.bind(server_id=...)` |
| Configuration inheritance | Namespace-level authentication and policies |
| Request model inference | `CreateServer`, `UpdateServer` |
| Response model inference | Operation return annotations |
| Generic response models | `Page[Server]`, `Page[World]` |
| Custom error mapping | `ServerNotFoundError` |
| Empty responses | DELETE returning HTTP 204 |
| Action operations | Start, stop, restart, ban, and unban |
| Alternative response models | `ServerJob`, `PlayerBanStatus` |
| Binary responses | World download |
| Multipart requests | Server icon upload |
| Pagination | Servers, worlds, players, and logs |

## Scope

This document describes a fictional API and proposed Endpoint usage.

The component interfaces, model names, binding mechanisms, and
operation declarations are architectural sketches intended to
explore implementation options. They are not finalized Endpoint
interfaces.

The `/servers/v1` namespace path intentionally uses namespace-level
versioning rather than the original API-wide `/v1/servers` convention.