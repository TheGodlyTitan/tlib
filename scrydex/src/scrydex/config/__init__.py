"""SDK configuration and where its values come from.

One `ScrydexConfig` serves every client, and the client it is handed to
is what decides which half of it has to be filled: a client that reaches
the API calls `ScrydexConfig.credentials` and refuses to start without
both of them, while a local client never asks.

Split into one section per part of the SDK a value controls. The
credentials and the plan stay at the top level; everything else lives in
`HTTPConfig`, `StorageConfig`, `ImagesConfig` or `WebhookConfig`.
``docs/config.md`` records the precedence chain and the sections.
"""
from .utils import *
from .types import *
from .model import *
from .http import *
from .storage import *
from .images import *
from .webhook import *
from .scrydex import *


__all__ = (
    "default_cache_dir",
    "default_cache_db",
    "get_env_fallback",
    "Seconds",
    "TTL",
    "Port",
    "URLPath",
    "ConfigModel",
    "HTTPConfig",
    "StorageConfig",
    "ImagesConfig",
    "WebhookConfig",
    "ScrydexConfig",
)
