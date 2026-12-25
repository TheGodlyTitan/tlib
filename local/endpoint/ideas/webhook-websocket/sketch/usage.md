# Scratchpad: `@hook` and `@socket`

Usage only. Nothing here exists yet, and none of it is an implementation design.

## Webhooks: `endpoint.ext.webhook`

```python
from endpoint.ext.webhook import TimestampedSignature, SignatureError, Webhook, hook
from endpoint import PydanticAdapter


class AcmeHooks(Webhook):
    """Events Acme sends."""

    ADAPTER   = PydanticAdapter
    SIGNATURE = TimestampedSignature("acme-signature")
    EVENT_KEY = "type"                       # body field that names the event

    @hook("order.created")
    def order_created(self, event: OrderCreated) -> None:
        print(event.order.id)

    @hook("order.cancelled", "order.refunded")
    def order_closed(self, event: OrderClosed) -> None: ...

    @hook()                                  # anything not named above
    def unhandled(self, event: dict[str, Any]) -> None: ...
```

Your web framework receives the request and hands it over:

```python
hooks = AcmeHooks(secret=os.environ["ACME_WEBHOOK_SECRET"])

@app.post("/hooks")
async def receive(request: Request) -> Response:
    try:
        hooks.receive(await request.body(), request.headers)   # verify, decode, dispatch
    except SignatureError:
        return Response(status_code=401)
    return Response(status_code=204)
```

Async handlers use `AsyncWebhook`, `async def` and `await hooks.receive(...)`,
the same split as `Resource` and `AsyncResource`.

## WebSockets: `endpoint.ext.websocket`

A socket is declared like an operation, on a resource:

```python
from endpoint.ext.websocket import AsyncSocket, SocketClosedError, socket
from endpoint import AsyncClient, AsyncResource, BearerAuth, PydanticAdapter, Query, mount


class Trades(AsyncResource[Trade]):
    """Live trades."""

    @socket("/{symbol}")
    def watch(
        self,
        symbol: str,
        depth:  Annotated[int, Query()] = 10,
    ) -> AsyncSocket[Trade, Command]:        # receives Trade, sends Command
        ...


class Exchange(AsyncClient):
    HOST    = "https://api.example.com"
    ADAPTER = PydanticAdapter

    @mount(path="/stream")
    def trades(self) -> Trades: ...
```

```python
async with Exchange(auth=BearerAuth(token)) as api:
    async with api.trades.watch("BTC", depth=5) as ws:
        await ws.send(Command(action="subscribe"))

        async for trade in ws:               # ends on a normal close
            print(trade.price)
```

A dropped connection raises `SocketClosedError`. Reconnecting is the caller's job:

```python
while True:
    try:
        async with api.trades.watch("BTC") as ws:
            async for trade in ws:
                await save(trade)
        break
    except SocketClosedError:
        await asyncio.sleep(5)
```

## Open choices

1. **Dispatch.** `@hook` makes Endpoint run handlers. Your 23 December notes
   advised against that, though it still opens no port here.
2. **Names.** This uses `webhook` and `websocket` as you wrote them. The notes
   use `webhooks` and `websockets`.
3. **Blocking sockets.** Only async is shown.
4. **Reconnecting.** Left to the caller, as the notes advise.