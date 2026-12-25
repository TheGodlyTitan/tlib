"""The Scrydex API as Endpoint declarations, and what sends them.

Nothing outside this package handles an Endpoint error or response.
"""
from .path import *
from .request import *
from .stored_response import *
from .response import *
from .records import *
from .game import *
from .account import *
from .client import *


__all__ = (
    "ApiPath",
    "ApiRequest",
    "path_of",
    "request_key",
    "StoredResponse",
    "ScrydexResponse",
    "PagesAPI",
    "RecordsAPI",
    "CardsAPI",
    "ExpansionsAPI",
    "GameAPI",
    "AccountAPI",
    "USAGE_PATH",
    "ApiClient",
)
