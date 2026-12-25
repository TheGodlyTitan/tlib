from __future__ import annotations
from typing import ClassVar

from endpoint import AsyncResource, operation, Response

from .request import ApiRequest, path_of


__all__ = (
    "AccountAPI",
    "USAGE_PATH",
)


USAGE_PATH = "/account/v1/usage"
"""The account usage path, which costs no credit."""


class AccountAPI(AsyncResource[Response]):
    """The account behind the API key."""

    PATH: ClassVar[str] = "/account/v1"

    @operation.get("/usage")
    def usage(self) -> Response: ...

    def usage_request(self) -> ApiRequest:
        """Return the unsent request for this period's usage."""
        return ApiRequest.build(path_of(self, "/usage"), {}, self.usage)
