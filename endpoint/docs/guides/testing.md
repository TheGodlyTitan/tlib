# Testing

## Canned answers

```python
transport = MockTransport([Route.json("GET", "/items/1", {"id": 1})])
api       = MyClient(transport=transport)
api.items.retrieve(1)
transport.last.path, transport.last.query, transport.last.headers
```

Use `AsyncMockTransport` with an `AsyncClient`. A request no route matches
raises, since it usually means a path was built wrong.

## Sequences and failures

`script` queues answers to give in turn. An exception stands for a lost
connection:

```python
transport.script(
    TransportError("dropped"),
    Route("GET", "/items/1", 503),
    Route.json("GET", "/items/1", {"id": 1}),
)
```

Pass `RetryPolicy(base_delay=0.0)` so the test does not wait. Opened
streams are listed in `transport.streams`, so a test can check that each
one was closed.

## A whole API

`from_manifest` builds a transport from a JSON index of operations and
fixtures. `examples/minecraft/mock_data` is a complete one.

## Real HTTP

`tests/loopback.py` serves the parts of httpbin the contract tests need on
a loopback port. `tests/test_httpbin.py` runs each contract in both modes.
Start there when writing a new transport.
