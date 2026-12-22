"""Minecraft reference example, in both execution modes.

The API is fictional. ``manifest.json`` in ``mock_data/`` lists its
routes, with an answer for every one.
"""
from .aio import AsyncMinecraft
from .client import Minecraft
from .errors import (
    InventorySlotOccupiedError,
    ServerConflictError,
    ServerNotFoundError,
    WorldNotFoundError,
    MinecraftError,
)
from .models import (
    CreateServer,
    ServerStatus,
    UpdateServer,
    CatalogItem,
    CreateWorld,
    BanPlayer,
    GameMode,
    Account,
    Player,
    Server,
    World,
    Page,
)

__all__ = (
    "InventorySlotOccupiedError",
    "ServerConflictError",
    "ServerNotFoundError",
    "WorldNotFoundError",
    "MinecraftError",
    "AsyncMinecraft",
    "CreateServer",
    "ServerStatus",
    "UpdateServer",
    "CatalogItem",
    "CreateWorld",
    "BanPlayer",
    "Minecraft",
    "GameMode",
    "Account",
    "Player",
    "Server",
    "World",
    "Page",
)
