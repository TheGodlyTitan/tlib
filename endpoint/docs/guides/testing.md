# Testing

## Canned answers

```python
transport = MockTransport([Route.json("GET", "/items/1", {"id": 1})])
api       = MyClient(transport=transport)
api.items.retrieve(1)
transport.last.path, transport.last.query, transport.last.headers
```

Use `AsyncMockTransport` with an `AsyncClient`. A request no route matches
raises, since it usually means a path was built wrong. So does a URL without
an `http` scheme.

A route answers for any host. Name one to check where a request went:
`Route.json("GET", "/items/1", {"id": 1}, host="https://api.example.com")`.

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

## Broken declarations

An operation with no response model, or one naming a type that cannot be
resolved, raises only when it is first called. `check_operations` resolves
every operation without sending anything:

```python
def test_every_declaration_is_sound():
    check_operations(MyClient(transport=MockTransport([])))
```

It raises `DefinitionError` for the first broken one.

## Operations nothing calls

A wrong path is found only by calling it. `uncalled_operations` names each
operation a client declares and has not called:

```python
def test_every_operation_is_called():
    api = MyClient(transport=MockTransport(ROUTES))
    for call in CALLS:
        call(api)
    assert uncalled_operations(api) == []
```

An operation counts once its request was built, whatever came back. Each mount
of a component counts apart, and so does each of an operation's `formats`. Pass several clients to count their calls
together. `list_operations` returns the name, method and path of every
operation, to compare with an API's own list.

## Drift from an OpenAPI document

Where an API publishes one, compare the two so a new or removed operation fails
a test. The names of path parameters may differ, so they are left out:

```python
def shape(method: str, path: str) -> tuple[str, str]:
    return method.upper(), re.sub(r"{[^}]*}", "{}", path).rstrip("/")

def test_the_client_matches_the_document():
    with open("openapi.json", encoding="utf-8") as file:
        document = json.load(file)
    published = {
        shape(method, path)
        for path, item in document["paths"].items() for method in item
        if method in {"get", "put", "post", "delete", "patch", "head", "options"}
    }
    declared = {shape(op.method, op.path) for op in list_operations(MyClient)}
    assert declared == published
```

It compares methods and paths only, not parameters or models. Where `HOST` ends
in a prefix the document writes in its paths, add it to one side.

## A whole API

`from_manifest` builds a transport from a JSON index of operations and
fixtures. `examples/minecraft/mock_data` is a complete one.

## The examples

Each example keeps its tests beside it, in `examples/<name>/tests/`, and a plain
`pytest` from `endpoint/` runs them all. Name the folder to run one:

```bash
python -m pytest examples/github/tests
```

Endpoint's own tests, in `tests/`, use no example.

## Live services

The Congress, FRED and Stripe examples each have a `tests/live/` that calls the
real API. Neither a plain `pytest` nor CI collects them. Name one to run it:

```bash
python -m pytest examples/congress/tests/live
python -m pytest examples/fred/tests/live
python -m pytest examples/stripe/tests/live
```

They read `CONGRESS_API_KEY`, `FRED_API_KEY` and `STRIPE_API_KEY` from the
environment, then from the workspace's `.env`. A test whose key is missing is
skipped, and so is Stripe where the key is not a test-mode one. Keys are removed
from failure reports. Congress and FRED are only read, and the customers
created in Stripe are deleted.

## Real HTTP

`tests/loopback.py` serves the parts of httpbin the contract tests need on
a loopback port. `tests/test_transports.py` runs each contract in both modes.
Start there when writing a new transport.
