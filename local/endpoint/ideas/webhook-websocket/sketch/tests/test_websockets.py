"""Runs the sketch against a real server on this machine."""
from __future__ import annotations
from contextlib import asynccontextmanager
from dataclasses import dataclass
import asyncio
import logging

import pytest
from wsproto import ConnectionType, WSConnection
from wsproto.events import (
    AcceptConnection,
    CloseConnection,
    RejectConnection,
    Request,
    TextMessage,
)

from endpoint import (
    ResponseValidationError,
    AuthenticationError,
    ConfigurationError,
    TransportError,
    AsyncClient,
    BearerAuth,
)
from endpoint.ext.websockets import SocketClosedError, connect
from endpoint.testing import AsyncMockTransport


@dataclass
class Trade:
    price: int


class Api(AsyncClient):
    HOST         = "http://placeholder"
    QUERY_PARAMS = {"key": "secret-in-query"}


@asynccontextmanager
async def serve():
    """Yield a server's address and the handshakes it received."""
    seen = []

    async def handle(reader, writer):
        ws = WSConnection(ConnectionType.SERVER)
        try:
            while data := await reader.read(65536):
                ws.receive_data(data)
                for event in ws.events():
                    if isinstance(event, Request):
                        seen.append(event)
                        refused = "/refused" in event.target
                        answer  = (
                            RejectConnection(status_code=401) if refused
                            else AcceptConnection()
                        )
                        writer.write(ws.send(answer))
                    elif isinstance(event, TextMessage):
                        if event.data == '"drop"':
                            return
                        if event.data == '"bye"':
                            writer.write(ws.send(CloseConnection(1000)))
                        elif event.data == '"fail"':
                            writer.write(ws.send(CloseConnection(4001, "no")))
                        else:
                            writer.write(ws.send(TextMessage(event.data)))
                    elif isinstance(event, CloseConnection):
                        return
                await writer.drain()
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    async with server:
        yield f"127.0.0.1:{server.sockets[0].getsockname()[1]}", seen


def run(scenario):
    async def main():
        async with serve() as (address, seen):
            auth = BearerAuth("token")
            async with Api(host=f"http://{address}", auth=auth) as api:
                await scenario(api, address, seen)

    asyncio.run(asyncio.wait_for(main(), 10))


def test_messages_are_models_until_a_normal_close():
    async def scenario(api, address, seen):
        async with connect(api, "/live/{room}", Trade, {"room": "a b"}) as ws:
            await ws.send({"price": 1})
            await ws.send({"price": 2})
            await ws.send("bye")
            assert [trade async for trade in ws] == [Trade(1), Trade(2)]
            with pytest.raises(SocketClosedError):
                await ws.receive()
        assert seen[0].target == "/live/a%20b?key=secret-in-query"
        assert (b"authorization", b"Bearer token") in seen[0].extra_headers

    run(scenario)


@pytest.mark.parametrize(("word", "code"), [("drop", None), ("fail", 4001)])
def test_any_other_end_raises_its_own_class(word, code):
    async def scenario(api, address, seen):
        with pytest.raises(SocketClosedError) as caught:
            async with connect(api, "/live", Trade) as ws:
                await ws.send(word)
                async for _ in ws:
                    pass
        assert caught.value.code == code

    run(scenario)


def test_a_bad_message_leaves_the_socket_open():
    async def scenario(api, address, seen):
        async with connect(api, "/live", Trade) as ws:
            await ws.send({"cost": 1})
            with pytest.raises(ResponseValidationError):
                await ws.receive()
            await ws.send({"price": 3})
            assert await ws.receive() == Trade(3)

    run(scenario)


def test_a_refused_handshake_is_the_status_error():
    async def scenario(api, address, seen):
        with pytest.raises(AuthenticationError) as caught:
            async with connect(api, "/refused", Trade):
                pass
        assert caught.value.status_code == 401

    run(scenario)


def test_credentials_stay_on_the_clients_origin():
    async def scenario(api, address, seen):
        other = address.replace("127.0.0.1", "localhost")
        async with connect(api, f"ws://{other}/live", Trade):
            pass
        assert "authorization" not in str(seen[0].extra_headers).lower()
        assert "secret-in-query" not in seen[0].target

    run(scenario)


def test_a_query_is_not_logged(caplog):
    caplog.set_level(logging.DEBUG)

    async def scenario(api, address, seen):
        async with connect(api, "/live", Trade):
            pass

    run(scenario)
    assert "/live" in caplog.text
    assert "secret-in-query" not in caplog.text


def test_cancelling_closes_the_socket():
    async def scenario(api, address, seen):
        async def wait():
            async with connect(api, "/live", Trade) as ws:
                await ws.receive()

        task = asyncio.create_task(wait())
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    run(scenario)


def test_what_cannot_be_opened_says_so():
    async def unreachable():
        async with Api(host="http://127.0.0.1:1") as api:
            with pytest.raises(TransportError):
                async with connect(api, "/live", Trade):
                    pass
        async with Api(transport=AsyncMockTransport([])) as api:
            with pytest.raises(ConfigurationError):
                async with connect(api, "/live", Trade):
                    pass

    asyncio.run(unreachable())
