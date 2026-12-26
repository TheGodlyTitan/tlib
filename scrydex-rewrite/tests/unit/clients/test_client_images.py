"""The `images` property: built on first use and closed with the client."""
from __future__ import annotations

import pytest

from endpoint import Response
from endpoint.testing import AsyncMockTransport

from scrydex import ImageClient, PokemonClient
from scrydex.config import ScrydexConfig
from scrydex.errors import LibraryError
from scrydex.images import ImageSession


URL = "https://images.scrydex.com/pokemon/me1-1/large"


@pytest.fixture
def transport(monkeypatch):
    """Answer every image session from a mock."""
    mock = AsyncMockTransport(fallback=lambda request: Response(
        200, {"content-type": "image/png"}, b"png", request,
    ))
    monkeypatch.setattr(ImageSession, "default_transport", lambda self: mock)
    return mock


def build(tmp_path) -> PokemonClient:
    return PokemonClient(ScrydexConfig(
        api_key = "key-not-to-be-sent",
        team_id = "team-not-to-be-sent",
        storage = {"enabled": False},
        images  = {"directory": tmp_path},
    ))


async def test_images_are_built_once_and_closed_with_the_client(tmp_path, transport):
    client = build(tmp_path)
    images = client.images

    assert isinstance(images, ImageClient)
    assert client.images is images
    assert await images.get_bytes(URL) == b"png"
    assert (tmp_path / "pokemon/me1-1/large").exists()

    sent = str(dict(transport.last.headers)).lower()
    assert "not-to-be-sent" not in sent
    assert "x-api-key" not in sent and "x-team-id" not in sent

    await client.close()
    with pytest.raises(LibraryError, match="closed"):
        await images.get_bytes(URL.replace("me1-1", "me1-2"))


async def test_images_use_the_transport_the_client_was_given(tmp_path):
    given = AsyncMockTransport(fallback=lambda request: Response(
        200, {"content-type": "image/png"}, b"png", request,
    ))
    client = PokemonClient(ScrydexConfig(
        api_key = "key-not-to-be-sent",
        team_id = "team-not-to-be-sent",
        storage = {"enabled": False},
        images  = {"directory": tmp_path},
    ), transport=given)
    try:
        assert await client.images.get_bytes(URL) == b"png"
    finally:
        await client.close()
    assert given.last.url == URL
    assert "not-to-be-sent" not in str(dict(given.last.headers))


async def test_close_builds_no_image_client(tmp_path):
    client = build(tmp_path)

    await client.close()

    assert "images" not in vars(client)
    with pytest.raises(LibraryError, match="closed"):
        _ = client.images
