"""Holds the models the Minecraft reference client decodes into.

Pydantic is this example's choice, not the framework's: the same client
works with msgspec structs, dataclasses or plain dicts by naming a
different adapter. Nothing here inherits from Endpoint.

The API is fictional. ``manifest.json`` in ``mock_data/`` lists its
routes and responses.
"""
from __future__ import annotations
from enum import StrEnum

from pydantic import BaseModel


__all__ = (
    "ServerStatistics",
    "InventorySlot",
    "ServerSettings",
    "CreateServer",
    "UpdateServer",
    "ServerStatus",
    "CatalogItem",
    "CreateWorld",
    "BanPlayer",
    "Pagination",
    "ServerJob",
    "GameMode",
    "Account",
    "Player",
    "Server",
    "World",
    "Page",
)


class ServerStatus(StrEnum):
    """The lifecycle state a server is in."""

    ONLINE      = "online"
    OFFLINE     = "offline"
    STARTING    = "starting"
    STOPPING    = "stopping"
    MAINTENANCE = "maintenance"


class GameMode(StrEnum):
    """The rule set a server runs under."""

    SURVIVAL  = "survival"
    CREATIVE  = "creative"
    ADVENTURE = "adventure"
    HARDCORE  = "hardcore"


# ── Envelopes ────────────────────────────────────────────────────────────────

class Pagination(BaseModel):
    """Cursor state for one page of a collection.

    Attributes
    ----------
    next_cursor : `str` | `None`
        The token to pass as ``cursor`` for the next page. `None` ends
        the traversal.
    """

    has_more:    bool
    next_cursor: str | None = None


class Page[ItemT](BaseModel):
    """One page of a collection, with its cursor state.

    Generic over its item type, so one envelope serves every listing the
    API exposes. Iterate ``page.data`` rather than the page: Pydantic's
    own ``__iter__`` yields field pairs, and overriding it would break
    ``dict(page)``.
    """

    data:       list[ItemT]
    pagination: Pagination

    @property
    def items(self) -> list[ItemT]:
        """Return this page's items, for ``.items()`` to walk."""
        return self.data

    def __len__(self) -> int:
        return len(self.data)


# ── Resources ────────────────────────────────────────────────────────────────

class Server(BaseModel):
    """One game server and its current occupancy."""

    id:               str
    owner_account_id: str
    name:             str
    version:          str
    status:           ServerStatus
    game_mode:        GameMode
    max_players:      int
    online_players:   int
    is_public:        bool


class CreateServer(BaseModel):
    """The body a server-creation request sends.

    `version` left `None` is not sent, and the API chooses one.
    """

    name:        str
    game_mode:   GameMode   = GameMode.SURVIVAL
    max_players: int        = 20
    is_public:   bool       = True
    version:     str | None = None


class UpdateServer(BaseModel):
    """The body a partial server update sends.

    Every field is optional, and `None` fields are dropped before the
    request is encoded, so a patch carries only what it changes.
    """

    name:        str | None  = None
    game_mode:   GameMode | None = None
    max_players: int | None  = None
    is_public:   bool | None = None


class ServerJob(BaseModel):
    """An accepted asynchronous action against a server.

    Attributes
    ----------
    job_id : `str`
        Identifies the queued action. The API specifies no endpoint for
        polling it.
    """

    server_id: str
    job_id:    str
    status:    str


class ServerSettings(BaseModel):
    """The mutable configuration of one server."""

    server_id:     str
    difficulty:    str
    pvp:           bool
    view_distance: int
    allow_flight:  bool


class ServerStatistics(BaseModel):
    """Current measurements of one server.

    Attributes
    ----------
    uptime_seconds : `int`
        Seconds since the server last started.
    """

    server_id:          str
    uptime_seconds:     int
    online_players:     int
    average_latency_ms: int


class World(BaseModel):
    """One world belonging to a server.

    Attributes
    ----------
    seed : `int`
        The world-generation seed.
    """

    id:        str
    server_id: str
    name:      str
    dimension: str
    seed:      int


class CreateWorld(BaseModel):
    """The body a world-creation request sends."""

    name:      str
    dimension: str = "overworld"
    seed:      int | None = None


class Player(BaseModel):
    """One character's state inside a server."""

    id:         str
    account_id: str
    server_id:  str
    world_id:   str
    username:   str
    online:     bool


class BanPlayer(BaseModel):
    """The body a ban request sends."""

    reason: str


class InventorySlot(BaseModel):
    """One slot of a player's inventory.

    Attributes
    ----------
    slot : `int`
        Zero-based index, below the inventory's capacity.
    durability : `int` | `None`
        Remaining durability. `None` for an item that does not wear.
    """

    slot:       int
    item_id:    str | None = None
    quantity:   int        = 0
    durability: int | None = None

    @property
    def is_empty(self) -> bool:
        """Return whether this slot holds nothing."""
        return self.item_id is None or self.quantity == 0


class Account(BaseModel):
    """One user account."""

    id:           str
    username:     str
    display_name: str
    created_at:   str


class CatalogItem(BaseModel):
    """One item definition, independent of any player's state.

    Attributes
    ----------
    id : `str`
        A namespaced identifier such as ``minecraft:apple``.
    max_durability : `int` | `None`
        Durability when new. `None` for an item that does not wear.
    """

    id:             str
    name:           str
    max_stack_size: int
    max_durability: int | None
