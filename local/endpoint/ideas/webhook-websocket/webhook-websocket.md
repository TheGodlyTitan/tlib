# Webhooks and WebSockets in Endpoint

Written 2026-12-23, against `endpoint` 0.1.0 and `httpx2` 2.18.2. The [sketch](sketch/)
runs and is tested, but nothing in `endpoint/` was changed.

## Verdict

| | Should Endpoint include it? | When |
|---|---|---|
| **Webhooks: prove and decode a delivery** | **Yes**, as `endpoint.ext.webhooks` | Now. Small, no dependency, and Scrydex already needs it |
| **Webhooks: listen on a port, run handlers** | **No** | Belongs to a web framework, or to the SDK |
| **WebSockets: open a typed, signed socket** | **Yes in principle**, as `endpoint.ext.websockets` | When a real API needs it. None in this workspace does |
| **WebSockets: reconnect, resubscribe, channels** | **No** | Every API does this differently |

`endpoint.ext` is the right place for both. The one part of the idea I would not adopt is
the goal of a **"universal API infrastructure platform"**. The README says Endpoint's niche
is "narrow and worth stating plainly", and that is a strength. A smaller claim covers both
extensions: *Endpoint handles every way a hand-written SDK talks to its API.* A webhook is
the API calling the SDK, and a socket is a request that stays open. Hosting servers is
neither.

This does reverse an early decision. `legacy/outline.md` lists "No inbound dispatch, no
webhook hosting, no WebSockets", and lets a deferred feature return "only when a reference
integration cannot be written without it". The verdict follows that rule: webhooks have an
integration, WebSockets do not yet, and hosting stays out.

## Webhooks

### Why yes

- **There is a real consumer.** Scrydex signs with `t=<seconds>,v1=<hex>`, the format
  Stripe uses, and Endpoint already has a Stripe example.
- **It passes your own test.** `prompts/scrydex-rewrite.md` places webhooks in Scrydex, but
  also asks "whether an unrelated API would need it". Signature checking: yes. Scrydex's
  events, game filters and `on_*` handlers: no. Those stay there.
- **It is easy to get wrong.** Scrydex's own careful version has two faults, both
  reproduced (see [Found on the way](#found-on-the-way)).
- **It costs little.** Standard library only, and it reuses the SDK's adapter, so events
  are Pydantic, msgspec or dataclass models like every response.

### Why not the listener

Scrydex's `receiver.py` is 486 lines. Signature checking is about 70 of them. Much of the
rest is a small HTTP server, with limits on header size, body size, read time and
connections, and its own docstring says it has no TLS, keep-alive or chunked bodies. In
Endpoint, that would be a public-facing server to keep secure for every SDK, when FastAPI,
Starlette and Flask already do the job.

So do not expect this to shrink Scrydex much. The gain is one tested copy of the
security-sensitive part.

### Usage

```python
from endpoint.ext import webhooks

hook = webhooks.Webhook(
    webhooks.TimestampedSignature("stripe-signature", secret),
    PydanticAdapter(),
)

@app.post("/hooks")
async def receive(request: Request) -> None:
    event = hook.parse(await request.body(), request.headers, Event)
```

| Name | Job |
|---|---|
| `Webhook` | Verify, then decode. An unproved body is never decoded |
| `Signature` | Protocol with one method, `verify(body, headers)`, for any other scheme |
| `TimestampedSignature` | `t=…,v1=…` in one header: Stripe, Scrydex |
| `StandardSignature` | [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks), HMAC version |
| `SignatureError` | One error for every refusal. Answer it with 401 |

Both schemes refuse a delivery more than 300 seconds old, accept several secrets so one can
be rotated, and refuse an empty secret, which anyone could sign with.

`Webhook` is not attached to a client. The signing secret is not the API credential, and a
service may receive webhooks without ever calling the API.

**Left out:** duplicate detection (it needs storage the application owns), and GitHub's
scheme, which has no timestamp and is a few lines against `Signature`.

## WebSockets

### Why yes, in principle

`httpx2` already includes a WebSocket client, so Endpoint would write no protocol code. It
would add what it adds to HTTP:

| Endpoint adds | Using |
|---|---|
| Host, path parameters, default headers and query | `client.url_for`, `direct_call` |
| Credentials, only on the client's own origin | `runtime.auth` |
| A refused handshake as `AuthenticationError` and so on | the client's `ERRORS` map |
| Typed messages | the client's adapter |
| Queries kept out of the log | `hide_queries` |

It also hides several sharp edges in `httpx2`, each confirmed by running it:

| Raw `httpx2` | In the sketch |
|---|---|
| Its socket errors are not `httpx2.HTTPError`, so Endpoint's `translate_errors` misses them | Raised as `TransportError` |
| Any exception inside the block, even your own `KeyError`, arrives as an `ExceptionGroup` | Arrives as itself |
| Receiving again after a close waits forever | Raises again |

### Why not yet

- **Nobody needs it.** No package or example here uses a WebSocket, and iCollect's Discord
  connection belongs to its Discord library. I found no sign of a Scrydex socket feed, though a
  search turned up no Scrydex documentation at all, so check that.
- **The API would be a guess.** Real socket APIs differ in how they log in (header, query,
  or first message), subscribe, keep alive and resume. One real integration will show which
  of those the design must allow for.
- **It is the costlier half.** It relies on a young part of a young library, and raises the
  minimum `httpx2` version.

### Usage

```python
from endpoint.ext import websockets

async with websockets.connect(client, "/stream/{symbol}", Trade, {"symbol": "BTC"}) as ws:
    await ws.send({"subscribe": "trades"})
    async for trade in ws:          # Trade, under mypy --strict
        print(trade.price)
```

A normal close ends the loop. A lost connection raises `SocketClosedError`, so it cannot be
mistaken for the end of the data. A message that does not fit the model raises, and the
socket stays open.

An API whose sockets are on another host gets a second client with that `host`. Passing the
other URL to the first client works, but sends no credentials, as with any foreign URL.

### Limits of the sketch

- **Async only.** `httpx2` has a blocking session, but it runs on threads.
- **JSON only**, and one message type per socket. Use a tagged union for several.
- **No credential renewal** after a 401, unlike an ordinary call.
- **A refused handshake has no body**, because `httpx2` closes it unread. The status is
  right, but `detail` is empty.
- **`on_response` is not called.**
- **`AsyncMockTransport` cannot open a socket.** Tests use a local server.

## What adding it involves

The import works as you wrote it. `ext` sits above every other package, and nothing in
Endpoint may import from it. Importing `endpoint.ext.websockets` needs no extra; opening a
socket does.

### Phase 1: webhooks

1. Copy `sketch/ext/__init__.py` and `sketch/ext/webhooks/` into `src/endpoint/ext/`, and
   the tests into `tests/`.
2. Add `ext` as a last layer in `tests/test_layers.py` and `docs/architecture.md`. Without
   this the suite fails; with `ext` copied in, it was the only one of 1,645 tests that did.
3. Make the layer test look one folder deeper. It reads `*/*.py`, so it would not see
   `ext/webhooks/*.py`, and the one-class rule would go unchecked there.
4. Add a guide, a changelog entry, and an event to the Stripe example.

**Done when** the Stripe example verifies and decodes an event, and the Scrydex rewrite can
drop its own `verify`.

### Phase 2: WebSockets, once an API needs them

1. Add the extra `websockets = ["httpx2[ws]>=2.7.0"]`. **Not 2.6.0**, the first release with
   WebSockets: there, a dropped connection hangs forever. The base requirement can stay at
   2.0.0.
2. Move the opening of the socket into `AsyncHTTPXTransport`, beside `stream()`. The sketch
   imports private helpers from `endpoint.transports` to avoid changing Endpoint.
3. Make `endpoint.twin` refuse a module that calls `connect`. Today it writes a blocking
   version that cannot work, with no warning.
4. Add the extra to `scripts/check_package.py`, and a way to test sockets to
   `endpoint.testing`.

**Done when** an example of a real API logs in, subscribes, and survives a dropped
connection using only the public names.

## Questions for you

1. **Is there an API you want WebSockets for?** If so, it should shape Phase 2, and Phase 2
   can start. If not, I would leave it as this sketch.
2. **Is verifying without hosting enough?** If you wanted `client.run()` in Endpoint, as
   Scrydex has, that is a different and larger proposal, and I would argue against it.

## Found on the way

Both are in Scrydex's `WebhookReceiver.verify`, and neither was changed:

- **Rotated secrets.** When a header has two `v1` values, only the last is checked, so a
  genuine delivery can be refused. This matters only if Scrydex sends two during a rotation,
  which I could not confirm.
- **Wrong exception.** A signature with a non-ASCII character raises `TypeError`, not
  `WebhookSignatureError`. Its own listener still answers 400, but an application calling
  `client.parse` would answer 500.

Server-sent events may be worth more than WebSockets. Endpoint can already stream them as
lines with `iter_lines()`, and `httpx2` has a parser since 2.5.0.

## How this was checked

- 31 sketch tests pass on `httpx2` 2.18.2 with warnings as errors. Socket tests use a real
  server on this machine, and the Standard Webhooks signature comes from the
  `standardwebhooks` package.
- The 9 socket tests also pass on eight releases from 2.7.0 to 2.17.2. One fails on 2.6.0.
- `mypy --strict` and `ruff` pass on the extension.
- **Not checked:** any live API, TLS, a proxy, Python 3.12 or 3.13, or pyright.

To run the tests, from `sketch/`, with `endpoint`, `httpx2[ws]>=2.7.0` and `pytest`
installed:

```bash
python -m pytest tests --rootdir .
```
