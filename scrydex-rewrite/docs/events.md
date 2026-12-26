# Events and webhooks

Scrydex can send an event when prices or population reports change. The event
names the expansions, not the new values.

## Set up

1. Register a public HTTPS URL at Scrydex and pick the events.
2. Set the signing secret as `SCRYDEX_WEBHOOK_SECRET`.
3. Pass a `webhook` section, so the client can receive.

```python
from scrydex import Scrydex, ScrydexConfig
from scrydex.events import PriceUpdate

client = Scrydex(ScrydexConfig(webhook={}))


@client.event
async def on_raw_price_update(event: PriceUpdate) -> None:
    print(event.tcg, event.expansion_ids)


await client.close()
```

`client.run()` sets up logging and listens until Ctrl+C. Inside a running event
loop, use `await client.start()`. Both close the client when they end. A
subclass can define methods with the handler names instead.

**Put a public webhook port behind a proxy.** The built-in listener has no TLS.
The proxy must do TLS and limit request size and connections.

## Handlers

| Name | Called for |
|---|---|
| `on_raw_price_update` | Raw price changes. |
| `on_graded_price_update` | Graded price changes. |
| `on_price_update` | Both. |
| `on_pop_report_update` | Population report changes. |
| `on_event` | Every event, after the handlers above. |
| `on_ready` | The port is open. It takes no argument. |

Handlers are `async def`. Several can share a name. A handler that raises is
logged and the others still run.

```python
from scrydex import TCG
from scrydex.events import PopulationUpdate


@client.event("on_pop_report_update", tcg=TCG.POKEMON, expansion_ids=["base1"])
async def watch(event: PopulationUpdate) -> None:
    ...
```

With `expansion_ids`, the event a handler gets lists only the matches. A client
for one game takes no `tcg`.

## What an event does

Before any handler runs, the client marks the stored cards of those expansions
as stale, in the database file. That costs nothing. The next read that asks for
that data, such as `get_card(id, raw_prices=True)`, buys it again. So you often
need no handler. A read without that keyword still returns the stored card, with
its old values.

`max_age` on a sync counts age alone, so a price handler that wants fresh rows
leaves it out. See [syncing](syncing.md#max_age).

## Deliveries

The listener checks the `X-Scrydex-Signature` header and refuses a signature
more than 300 seconds old or new. It answers 200 once the rows are marked, then
runs the handlers. If marking fails it answers 500, so Scrydex sends it again.
It remembers the last 1024 event IDs, so a repeat is not handled twice. The
memory is lost when the process ends.

## With your own web server

```python
from scrydex import WebhookError, WebhookSignatureError


async def handle(body: bytes, headers: dict[str, str]) -> int:
    try:
        event = client.parse(body, headers)
    except WebhookSignatureError:
        return 401
    except WebhookError:
        return 400
    await client.dispatch(event)
    return 200
```

Give `parse` the body exactly as it arrived. `parse` and `dispatch` do not
leave out repeated deliveries.
