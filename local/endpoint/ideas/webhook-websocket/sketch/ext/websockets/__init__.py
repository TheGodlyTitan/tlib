"""Opens a WebSocket with an `AsyncClient`'s host, credentials and models.

Needs ``endpoint[websockets]``. It has no blocking form, and it neither
reconnects nor subscribes again: what to send after a reconnect is each
API's own protocol.
"""
from .connect import connect
from .errors import SocketClosedError
from .socket import Socket


__all__ = (
    "SocketClosedError",
    "connect",
    "Socket",
)
