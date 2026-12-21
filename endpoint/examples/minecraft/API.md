# Minecraft API — Endpoint Reference

Fictional API. All paths are relative to the illustrative base URL `https://api.minecraft.com/v1`. Do not send real requests to this host. All examples are independent snapshots, not sequential mutations.

## Routes

The [fixture manifest](mock_data/manifest.json) includes the concrete example path, query, authentication, request and response fixture, media type and expected status for every operation.

### Servers

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/servers` | List public servers (authenticated owners may include their own private servers). | none | 200 | `list_servers` |
| `POST` | `/servers` | Create a server. | bearer | 201 | `create_server` |
| `GET` | `/servers/{server_id}` | Retrieve a server (public servers can be viewed without authentication). | none | 200 | `get_server` |
| `PATCH` | `/servers/{server_id}` | Update a server. | bearer | 200 | `update_server` |
| `DELETE` | `/servers/{server_id}` | Delete a server. | bearer | 204 | `delete_server` |
| `POST` | `/servers/{server_id}/start` | Start a server. | bearer | 202 | `start_server` |
| `POST` | `/servers/{server_id}/stop` | Stop a server. | bearer | 202 | `stop_server` |
| `POST` | `/servers/{server_id}/restart` | Restart a server. | bearer | 202 | `restart_server` |

### Server players

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/servers/{server_id}/players` | List server players. | bearer | 200 | `list_server_players` |
| `GET` | `/servers/{server_id}/players/{player_id}` | Retrieve a server player. | bearer | 200 | `get_server_player` |
| `DELETE` | `/servers/{server_id}/players/{player_id}` | Remove a player from a server. | bearer | 204 | `remove_server_player` |
| `POST` | `/servers/{server_id}/players/{player_id}/ban` | Ban a player. | bearer | 200 | `ban_server_player` |
| `POST` | `/servers/{server_id}/players/{player_id}/unban` | Unban a player. | bearer | 200 | `unban_server_player` |

### Server worlds

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/servers/{server_id}/worlds` | List server worlds. | bearer | 200 | `list_worlds` |
| `POST` | `/servers/{server_id}/worlds` | Create a world. | bearer | 201 | `create_world` |
| `GET` | `/servers/{server_id}/worlds/{world_id}` | Retrieve a world. | bearer | 200 | `get_world` |
| `PATCH` | `/servers/{server_id}/worlds/{world_id}` | Update a world. | bearer | 200 | `update_world` |
| `DELETE` | `/servers/{server_id}/worlds/{world_id}` | Delete a world. | bearer | 204 | `delete_world` |
| `GET` | `/servers/{server_id}/worlds/{world_id}/download` | Download world data. | bearer | 200 | `download_world` |

### Server management

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/servers/{server_id}/settings` | Retrieve server settings. | bearer | 200 | `get_server_settings` |
| `PATCH` | `/servers/{server_id}/settings` | Update server settings. | bearer | 200 | `update_server_settings` |
| `GET` | `/servers/{server_id}/statistics` | Retrieve server statistics. | bearer | 200 | `get_server_statistics` |
| `GET` | `/servers/{server_id}/logs` | Retrieve server logs. | bearer | 200 | `get_server_logs` |
| `POST` | `/servers/{server_id}/icon` | Upload a server icon. | bearer | 201 | `upload_server_icon` |

### Accounts

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/accounts` | Search accounts. | bearer | 200 | `list_accounts` |
| `GET` | `/accounts/me` | Retrieve authenticated account. | bearer | 200 | `get_current_account` |
| `GET` | `/accounts/{account_id}` | Retrieve an account. | bearer | 200 | `get_account` |
| `PATCH` | `/accounts/{account_id}` | Update an account. | bearer | 200 | `update_account` |
| `GET` | `/accounts/{account_id}/servers` | List associated servers. | bearer | 200 | `list_account_servers` |
| `GET` | `/accounts/{account_id}/profile` | Retrieve account profile. | bearer | 200 | `get_account_profile` |
| `GET` | `/accounts/{account_id}/achievements` | List account achievements. | bearer | 200 | `list_achievements` |

### Friends

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/accounts/{account_id}/friends` | List account friends. | bearer | 200 | `list_friends` |
| `POST` | `/accounts/{account_id}/friends` | Add a friend. | bearer | 201 | `add_friend` |
| `DELETE` | `/accounts/{account_id}/friends/{friend_id}` | Remove a friend. | bearer | 204 | `remove_friend` |

### Players

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/players` | Search players. | bearer | 200 | `list_players` |
| `GET` | `/players/{player_id}` | Retrieve a player. | bearer | 200 | `get_player` |
| `GET` | `/players/{player_id}/statistics` | Retrieve player statistics. | bearer | 200 | `get_player_statistics` |
| `GET` | `/players/{player_id}/attributes` | Retrieve player attributes. | bearer | 200 | `get_player_attributes` |
| `PATCH` | `/players/{player_id}/attributes` | Update player attributes. | bearer | 200 | `update_player_attributes` |

### Inventories

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/players/{player_id}/inventory` | Retrieve player inventory. | bearer | 200 | `get_inventory` |
| `DELETE` | `/players/{player_id}/inventory` | Clear player inventory. | bearer | 204 | `clear_inventory` |
| `GET` | `/players/{player_id}/inventory/items` | List items. | bearer | 200 | `list_inventory_items` |
| `POST` | `/players/{player_id}/inventory/items` | Add an item to an empty slot. | bearer | 201 | `add_inventory_item` |
| `GET` | `/players/{player_id}/inventory/items/{slot}` | Retrieve a slot. | bearer | 200 | `get_inventory_slot` |
| `PUT` | `/players/{player_id}/inventory/items/{slot}` | Replace a slot. | bearer | 200 | `replace_inventory_slot` |
| `DELETE` | `/players/{player_id}/inventory/items/{slot}` | Clear a slot. | bearer | 204 | `clear_inventory_slot` |

### Catalog

| Method | Path | Description | Auth | Success | Fixture ID |
|---|---|---|---|---|---|
| `GET` | `/catalog/items` | List items definitions. | none | 200 | `list_catalog_items` |
| `GET` | `/catalog/items/{item_id}` | Retrieve a item definition. | none | 200 | `get_catalog_item` |
| `GET` | `/catalog/blocks` | List blocks definitions. | none | 200 | `list_catalog_blocks` |
| `GET` | `/catalog/blocks/{block_id}` | Retrieve a block definition. | none | 200 | `get_catalog_block` |
| `GET` | `/catalog/entities` | List entities definitions. | none | 200 | `list_catalog_entities` |
| `GET` | `/catalog/entities/{entity_id}` | Retrieve a entity definition. | none | 200 | `get_catalog_entity` |

## Example contracts

### Retrieve server

`GET /servers/srv_001` — 200 OK

```json
{
  "id": "srv_001",
  "owner_account_id": "acc_001",
  "name": "Survival World",
  "version": "1.21",
  "status": "online",
  "game_mode": "survival",
  "max_players": 100,
  "online_players": 2,
  "is_public": true
}
```

### List servers

`GET /servers?status=online&limit=1` — 200 OK

```json
{
  "data": [
    {
      "id": "srv_001",
      "owner_account_id": "acc_001",
      "name": "Survival World",
      "version": "1.21",
      "status": "online",
      "game_mode": "survival",
      "max_players": 100,
      "online_players": 2,
      "is_public": true
    }
  ],
  "pagination": {
    "has_more": true,
    "next_cursor": "cur_servers_2"
  }
}
```

### Create server

`POST /servers` — 201 Created

```json
{
  "name": "Creative World",
  "game_mode": "creative",
  "max_players": 50,
  "is_public": false
}
```

### Retrieve inventory

`GET /players/plr_001/inventory` — 200 OK

```json
{
  "player_id": "plr_001",
  "capacity": 36,
  "items": [
    {
      "slot": 0,
      "item_id": "minecraft:diamond_sword",
      "quantity": 1,
      "durability": 1200
    },
    {
      "slot": 1,
      "item_id": "minecraft:apple",
      "quantity": 16
    }
  ]
}
```

### Missing server

`GET /servers/srv_missing` — 404 Not Found

```json
{
  "error": {
    "code": "SERVER_NOT_FOUND",
    "message": "The requested server does not exist.",
    "request_id": "req_404"
  }
}
```
