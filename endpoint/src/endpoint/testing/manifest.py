from __future__ import annotations
from typing import TYPE_CHECKING, overload
import json

from .route import Route
from .transport import MockTransport
from .async_transport import AsyncMockTransport

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path as FilePath
    from typing import Any, Literal


__all__ = (
    "from_manifest",
)


@overload
def from_manifest(
    manifest:     FilePath,
    base_path:    str             = "",
    is_async:     Literal[False]  = False,
    fixture_root: FilePath | None = None,
) -> MockTransport: ...
@overload
def from_manifest(
    manifest:  FilePath,
    base_path: str = "",
    *,
    is_async:     Literal[True],
    fixture_root: FilePath | None = None,
) -> AsyncMockTransport: ...
@overload
def from_manifest(
    manifest:     FilePath,
    base_path:    str             = "",
    is_async:     bool            = False,
    fixture_root: FilePath | None = None,
) -> MockTransport | AsyncMockTransport: ...
def from_manifest(
    manifest:     FilePath,
    base_path:    str             = "",
    is_async:     bool            = False,
    fixture_root: FilePath | None = None,
) -> MockTransport | AsyncMockTransport:
    """Return a transport serving every operation a manifest indexes.

    The manifest is the machine-readable operation index a reference API
    ships: each entry names a method, a concrete example path and the
    fixture holding its response.

    Parameters
    ----------
    manifest
        Path to the ``manifest.json`` file.
    base_path
        Prefix to prepend to every manifest path, where the API's paths
        are relative to a versioned host such as ``/v1``.
    is_async
        Whether to build an `AsyncMockTransport` instead.
    fixture_root
        Directory the manifest's fixture paths resolve against. `None`
        uses the manifest's own directory, which is right only where the
        manifest records fixtures relative to itself.

    Notes
    -----
    A fixture is served as its entry's ``response.content_type``, and
    where there is none as what its filename implies.

    An entry whose fixture is `null` becomes an empty-bodied response,
    which is how a 204 operation is indexed.
    """
    root = fixture_root if fixture_root is not None else manifest.parent
    data = json.loads(manifest.read_text(encoding="utf-8"))

    routes = [
        read_route(entry, root, base_path)
        for entry in data.get("operations", [])
    ]
    if is_async:
        return AsyncMockTransport(routes)
    return MockTransport(routes)


def read_route(
    entry:     Mapping[str, Any],
    root:      FilePath,
    base_path: str = "",
) -> Route:
    """Return the route one manifest entry describes, its fixture read.

    Parameters
    ----------
    root
        Directory the entry's fixture path resolves against.
    base_path
        Prefix to prepend to the entry's path.
    """
    response = entry.get("response") or {}
    fixture  = response.get("fixture")
    path     = f"{base_path}{entry["example_path"]}"
    # The success status sits beside `response`, not inside it; a manifest
    # that nests it there is read too.
    status = int(entry.get("status", response.get("status", 200)))

    content = b""
    headers: dict[str, str] = {}
    if fixture is not None:
        content = (root / fixture).read_bytes()
        media   = response.get("content_type")
        if not (isinstance(media, str) and media.split(";")[0].strip()):
            media = media_type_of(fixture)
        headers = {"content-type": media}

    return Route(
        method  = entry["method"],
        path    = path,
        status  = status,
        content = content,
        headers = headers,
    )


def media_type_of(fixture: str) -> str:
    """Return the media type one fixture filename implies."""
    suffixes = {
        ".json": "application/json",
        ".zip":  "application/zip",
        ".png":  "image/png",
    }
    for suffix, media in suffixes.items():
        if fixture.endswith(suffix):
            return media
    return "application/octet-stream"
