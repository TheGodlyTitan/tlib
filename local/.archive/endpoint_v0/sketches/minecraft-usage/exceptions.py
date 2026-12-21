"""
EndpointException             # Endpoint-native
└── HTTPStatusError           # Endpoint-native
    ├── NotFoundError         # Endpoint-native (404)
    │   └── ServerNotFoundError
    └── ConflictError         # Endpoint-native (409)
        └── ServerConflictError
"""
from __future__ import annotations
from typing import ClassVar, Any

# Endpoint Native Exceptions

class EndpointException(Exception):
    pass


class HTTPStatusError(EndpointException):
    CODE: ClassVar[int]


class NotFoundError(HTTPStatusError):
    CODE = 404
    

class ConflictError(HTTPStatusError):
    CODE = 409

# Example Specific Exceptions

class ServerNotFoundError(NotFoundError):
    
    def __init__(self, id: Any) -> None:
        self.id = id


class ServerConflictError(ConflictError):
    pass
