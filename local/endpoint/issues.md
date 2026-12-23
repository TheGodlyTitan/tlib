# Endpoint issues

Findings from a review of `endpoint/src/endpoint/`, for whoever fixes them. Each
one was reproduced on 2026-12-22 with Python 3.14, `httpx2` 2.18.1, `pydantic`
2.14.4 and `msgspec` 0.23.0, against commit `574c686`. Settled decisions and
documented limits are left out. Paths are relative to `endpoint/src/endpoint/`
unless they start with `docs/`.

| ID | Title | Type | Severity | Effort | Status |
|---|---|---|---|---|---|
| I-001 | A generated idempotency key replaces the caller's own | bug | high | small | closed |
| I-002 | A marker inside a union or a `type` alias is ignored | bug | high | small | closed |
| I-003 | An annotation that cannot be resolved turns its parameter into a query parameter | design | high | small | closed |
| I-004 | A dataclass that inherits a generic one loses its model | bug | high | small | closed |
| I-005 | Values with no wire form are sent as their Python `repr` | bug | medium | medium | closed |
| I-006 | A path encoder is skipped for a bound value | bug | medium | small | closed |
| I-007 | A trailing slash cannot be sent | design | medium | medium | closed |
| I-008 | A failing cache store loses a successful response | bug | medium | small | closed |
| I-009 | A status error cannot be pickled or copied | bug | medium | small | closed |
| I-010 | An API's own names can clash with component and client attributes | design | medium | small | closed |
| I-011 | `bind` accepts the parameters of an overridden operation | bug | medium | small | closed |
| I-012 | `bind` fails or drops state for a component with its own `__init__` | design | medium | small | closed |
| I-013 | An operation declared on a client fails only when called | bug | medium | small | closed |
| I-014 | On Python 3.14, an operation named `list` breaks `list[...]` in its class | bug | medium | small | closed |
| I-015 | Client settings are not checked when the client is made | design | medium | medium | closed |
| I-016 | Complete and relative URLs are treated differently by each method | design | medium | medium | closed |
| I-017 | A body can be sent in a format its `Content-Type` does not name | bug | medium | small | closed |
| I-018 | Multipart bodies accept values that cannot be sent | bug | medium | medium | closed |
| I-019 | `bytes \| None`, `str \| None` and `Result[Stream]` are not understood | bug | medium | small | closed |
| I-020 | `HTTPXTransport` ignores its options when it is given a client | bug | medium | small | closed |
| I-021 | A short timeout is reported as the deadline passing | bug | medium | small | closed |
| I-022 | A nested mount silently replaces a value already bound | bug | medium | small | closed |
| I-023 | `AdapterRegistry` recurses for ever on a recursive `type` alias | bug | medium | small | closed |
| I-024 | `StdlibAdapter` resolves a dataclass's annotations again for every object | performance | medium | small | closed |
| I-025 | `MockTransport` accepts requests the real transport refuses | design | medium | medium | closed |
| I-026 | A stream cannot be read by line or by event | missing feature | medium | medium | closed |
| I-027 | There is no supported way to renew an expired token | missing feature | medium | large | closed |
| I-028 | `status=302` is not honoured when redirects are followed | bug | low | small | closed |
| I-029 | An unexpected success status does not say what was expected | design | low | small | closed |
| I-030 | A walk whose next page is the first one fetches it twice | bug | low | small | closed |
| I-031 | Errors from `next_page` are not Endpoint errors | design | low | small | closed |
| I-032 | `paginate` follows an empty token | bug | low | small | closed |
| I-033 | `lineage` means two things | design | low | small | closed |
| I-034 | The blocking and awaited classes repeat their request logic | design | low | small | closed |
| I-035 | Some parameter names cannot be used | design | low | small | closed |
| I-036 | Two parameters may claim one wire name | bug | low | small | closed |
| I-037 | Argument errors do not name the operation, and keyword-only is ignored | design | low | small | closed |
| I-038 | `StdlibAdapter` lets a `TypeError` from `__post_init__` escape | bug | low | small | closed |
| I-039 | `StdlibAdapter` refuses text for `int \| None` but takes it for `int` | design | low | small | closed |
| I-040 | A union of dataclasses takes the first whose fields all have defaults | design | low | medium | closed |
| I-041 | `CSVCodec` lets `csv.Error` escape and gives extra cells a `None` key | bug | low | small | closed |
| I-042 | A query API key is sent twice when a link already carries it | bug | low | small | closed |
| I-043 | `BasicAuth` accepts a username containing a colon | security | low | small | closed |
| I-044 | An `on_request` observer can change the request | bug | low | small | closed |
| I-045 | One call cannot switch off a client default | missing feature | low | medium | closed |
| I-046 | A blocking cache stops the event loop of an `AsyncClient` | docs | low | small | closed |
| I-047 | The cache key leaves out the body of a `GET` | bug | low | small | closed |
| I-048 | `Response.text()` keeps a byte order mark | bug | low | small | closed |
| I-049 | A closed lent client raises a raw `RuntimeError` | bug | low | small | closed |
| I-050 | The namespace and resource rule is applied unevenly to mixins | design | low | small | closed |
| I-051 | `RateLimit` reads one set of header names | missing feature | low | small | closed |
| I-052 | `endpoint.twin` can write code that does not run | bug | low | medium | closed |
| I-053 | An unclosed brace in a path is sent as text | bug | low | small | closed |
| I-054 | Type checkers refuse a union as a `response` | typing | low | medium | closed |
| I-055 | Several docstrings and one page describe behaviour that is not there | docs | low | small | closed |

## Running the evidence

Every example runs after this setup, with `endpoint/src` on the path. A comment
gives what happens today and what should.

```python
import asyncio, copy, pickle
from dataclasses import dataclass
from typing import Annotated, Any
from endpoint import *
from endpoint.testing import *

def reply(body=b"{}", status=200, kind="application/json", **headers):
    return lambda request: Response(
        status, {"content-type": kind, **headers}, body, request)

def client(component=None, body=b"{}", *, status=200, kind="application/json",
           wire=None, **settings):
    """Return a client with `component` mounted as `c`."""
    names = {k: settings.pop(k) for k in list(settings) if k.isupper()}
    if component is not None:
        def c(self): ...
        c.__annotations__ = {"return": component}
        names["c"] = namespace()(c)
    made = type("Api", (Client,), {"HOST": "https://api.test", **names})
    return made(transport=wire or MockTransport(
        fallback=reply(body, status, kind)), **settings)
```

## High

### I-001: A generated idempotency key replaces the caller's own

- **Type:** bug
- **Severity:** high
- **Effort:** small
- **Where:** `engine/requests.py`, `build_call`
- **Problem:** The key is read from `RequestOptions(idempotency_key=)` alone. A key the caller sends as a header, through a `Header` argument, `headers=` on an operation or a request, `HEADERS`, or `RequestOptions(headers=)`, is overwritten by a random one with no error. A caller who repeats a payment with the same key then pays twice. Both modes are affected.
- **Evidence:**

  ```python
  api = client(IDEMPOTENCY_HEADER="Idempotency-Key")
  api.request("POST", "/pay", dict, headers={"Idempotency-Key": "order-42"})
  print(api.transport.last.headers["Idempotency-Key"] == "order-42")  # actual: False | expected: True
  ```

- **Fix:** Before generating a key, look for the header in `merged` without regard to case, and use what is there as the request's `idempotency_key` too, so retries still see it. Test each of the five ways to set the header.
- **Breaking:** No, unless someone relies on the overwrite.
- **Status:** closed

### I-002: A marker inside a union or a `type` alias is ignored

- **Type:** bug
- **Severity:** high
- **Effort:** small
- **Where:** `binding/resolve.py`, `annotated_marker` and `names_options`
- **Problem:** Only a top-level `Annotated` is read. `Annotated[int, Query("pageSize")] | None`, a common way to write an optional argument, loses its alias, style and encoder, and a `Header` marker becomes a query parameter, which puts a header's value in the URL. `type Size = Annotated[...]` does the same, and a `type` alias of `RequestOptions` is not recognised. Nothing is reported.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/")
      def list(self, size: Annotated[int, Query("pageSize")] | None = None,
               token: Annotated[str, Header("X-Token")] | None = None) -> dict: ...

  api = client(Items)
  api.c.list(5, "secret")
  print(api.transport.last.query)  # actual: (('size', '5'), ('token', 'secret')) | expected: (('pageSize', '5'),)
  ```

- **Fix:** Open `type` aliases and look through union members for the marker, and refuse a union holding two. Test an optional marker, an alias, and both together, for each location.
- **Breaking:** Yes: a request built wrongly today changes.
- **Status:** closed

### I-003: An annotation that cannot be resolved turns its parameter into a query parameter

- **Type:** design
- **Severity:** high
- **Effort:** small
- **Where:** `binding/hints.py`, `type_hints`; `binding/resolve.py`, `plan_binding`
- **Problem:** An unresolved annotation is dropped unless its text contains `Path(`, `Query(`, `Header(` or `Body(`. Ruff's type-checking rules move imports under `TYPE_CHECKING`, so this is easy to reach. `options: RequestOptions | None` is then sent as `?options=RequestOptions(...)`, and the caller's timeout, headers and idempotency key are discarded. A shared marker alias such as `Limit` loses its marker the same way. `check_operations` reports nothing. An attribute that does not exist (`dt.nothing`) escapes as a raw `AttributeError`.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/")
      def list(self, options: "Opts | None" = None) -> dict: ...  # Opts imported under TYPE_CHECKING

  api = client(Items)
  api.c.list(options=RequestOptions(timeout=3))
  print(api.transport.last.query)  # actual: (('options', 'RequestOptions(timeout=3, deadline=None)'),) | expected: DefinitionError
  ```

- **Fix:** Raise `DefinitionError` for any parameter whose annotation cannot be resolved, as a return annotation already does. If that is too strict, refuse a `RequestOptions` value bound for the wire. Catch `AttributeError` too. `test_one_unresolvable_annotation_does_not_lose_the_others` covers today's behaviour and has to change.
- **Breaking:** Yes: a declaration that runs today would raise.
- **Status:** closed

### I-004: A dataclass that inherits a generic one loses its model

- **Type:** bug
- **Severity:** high
- **Effort:** small
- **Where:** `adapters/fields.py`, `member_types` and `fill_type`
- **Problem:** Type parameters are filled only from the target's own arguments. In `class CardPage(Page[Card])` nothing fills `T`, so it becomes `Any` and the items stay dictionaries, although the annotation says `list[Card]`. `Page[Card]` works. `binding/generics.py` already resolves inherited arguments for components.
- **Evidence:**

  ```python
  @dataclass
  class Card: name: str
  @dataclass
  class Page[T]: items: list[T]
  @dataclass
  class CardPage(Page[Card]): ...

  print(StdlibAdapter().decode(b'{"items": [{"name": "a"}]}', CardPage))  # actual: CardPage(items=[{'name': 'a'}]) | expected: CardPage(items=[Card(name='a')])
  ```

- **Fix:** Walk `__orig_bases__` when filling parameters, sharing the logic of `type_arguments`. `adapters` sits below `binding`, so the shared part has to move down. Test one and two levels of inheritance.
- **Breaking:** Yes, as a correction: such items become models.
- **Status:** closed

## Medium

### I-005: Values with no wire form are sent as their Python `repr`

- **Type:** bug
- **Severity:** medium
- **Effort:** medium
- **Where:** `messages/query.py`, `query_scalar` and `flatten_pairs`; also `messages/segments.py`, `encode_segment`, and the header rendering in `params/base.py`
- **Problem:** Everything unknown ends in `str(value)`. `None` inside a list, `bytes`, a generator, `dict.keys()`, and a set inside a mapping are all sent as Python text. So are a list in a path and a list in a header. The API sees a wrong value and the caller sees no error.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/{id}")
      def get(self, id: Any, ids: Any = None, tags: Annotated[Any, Header()] = None) -> dict: ...

  api = client(Items)
  api.c.get(b"x", [None, 1], ["a", "b"])
  last = api.transport.last
  print(last.path, last.query, last.headers["tags"])  # actual: /b'x' (('ids', 'None'), ('ids', '1')) ['a', 'b'] | expected: RequestValidationError
  ```

- **Fix:** Have `query_scalar` accept text, numbers, `Decimal`, `UUID`, dates, times and enums, treat any iterable as a collection, and raise `RequestValidationError` for the rest, naming the argument. An unknown class with its own `__str__` may be wanted, so decide whether to allow it. Test each location.
- **Breaking:** Yes: some calls that were sent now raise.
- **Status:** closed

### I-006: A path encoder is skipped for a bound value

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `operations/arguments.py`, `plan_call`
- **Problem:** `Path(encoder=)` runs on call arguments only. The same value given through `.bind()`, a mount or the client's `bound` is rendered without it, so one resource has two URLs.
- **Evidence:**

  ```python
  import datetime
  class Days(Namespace[dict]):
      @operation.get("/{day}")
      def get(self, day: Annotated[Any, Path(encoder=lambda d: f"{d:%Y%m%d}")]) -> dict: ...

  api = client(Days); day = datetime.date(2026, 1, 2)
  api.c.get(day); api.c.bind(day=day).get()
  print(api.transport.paths())  # actual: ['/20260102', '/2026-01-02'] | expected: ['/20260102', '/20260102']
  ```

- **Fix:** Apply the marker's encoder to a bound value the call did not replace. Test `bind`, a mount's fixed value and `bound=`.
- **Breaking:** Yes, for an SDK that encodes values by hand before binding.
- **Status:** closed

### I-007: A trailing slash cannot be sent

- **Type:** design
- **Severity:** medium
- **Effort:** medium
- **Where:** `messages/template.py`, `PathTemplate._normalise` and `join`
- **Problem:** Every trailing slash is removed, from `PATH`, an operation's path and `client.request`. An API that requires one, as Django REST Framework does by default, answers a `GET` with a redirect and may fail a `POST`. Only a complete URL keeps it. The normalising is tested, but the consequence is not in the known limitations.
- **Evidence:**

  ```python
  api = client()
  api.request("POST", "/users/", dict)
  print(api.transport.last.url)  # actual: https://api.test/users | expected: https://api.test/users/
  ```

- **Fix:** Options: keep a slash the operation's own path declares (then `"/"` under `PATH = "/users"` needs a rule); a client setting such as `TRAILING_SLASH`; or document the limit. `client.request` could keep the slash as written in any case.
- **Breaking:** Yes, for the first option.
- **Status:** closed

### I-008: A failing cache store loses a successful response

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `engine/exchange.py`, `exchange`
- **Problem:** Errors from `cache.get` and `cache.set` pass straight through. If SQLite reports "database is locked" while storing, the caller gets a raw `sqlite3.OperationalError` in place of a response that arrived. An unreadable entry is already treated as absent (`engine/entries.py`). Time spent in the store is not counted towards the deadline either.
- **Evidence:**

  ```python
  class Locked(MemoryCache):
      def set(self, key, value, ttl=None): raise OSError("database is locked")

  api = client(cache=Locked(), wire=MockTransport(fallback=reply(b'{"a": 1}', etag='"v1"')))
  api.request("GET", "/x", dict)  # raises: OSError | expected: {'a': 1}
  ```

- **Fix:** Catch `Exception` around both steps, log a warning, and carry on as if nothing were stored. Test a failing `get` and a failing `set` in both modes, and document it on the `Cache` protocol.
- **Breaking:** No.
- **Status:** closed

### I-009: A status error cannot be pickled or copied

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `errors/status.py`, `HTTPStatusError`; `errors/rules.py`, `combine_errors`
- **Problem:** `response` is a required argument that is not in `args`, so unpickling and `copy.copy` raise `TypeError`. In a `ProcessPoolExecutor` one 404 breaks the whole pool with `BrokenProcessPool`, and later jobs fail too. Task queues and log shippers that pickle errors are also affected. With `ERROR_BASE` set, the combined class cannot be imported by name, so pickling itself fails.
- **Evidence:**

  ```python
  error = NotFoundError("gone", Response(404))
  pickle.loads(pickle.dumps(error))  # raises: TypeError | expected: an equal error
  ```

- **Fix:** Define `__reduce__` to rebuild from the message, the response and, for a combined class, its two parents. Leave out the response's `raw` and decoder, which may not pickle. Test every error class, a subclass with its own `__init__`, and a combined one.
- **Breaking:** No.
- **Status:** closed

### I-010: An API's own names can clash with component and client attributes

- **Type:** design
- **Severity:** medium
- **Effort:** small
- **Where:** `components/base.py`, `BaseComponent.__init__`; `clients/base.py`, `BaseClient.__init__`; `mounts/mount.py`, `Mount.__set_name__`; `operations/base.py`, `BaseOperation.__set_name__`
- **Problem:** Mounts and operations are descriptors without `__set__`, so an instance attribute hides them. On a component `prefix`, `runtime`, `bound`, `fixed` and `lineage` give Endpoint's own value. On a client `host`, `runtime`, `transport`, `bound` and `closed` do. In the other direction a declaration replaces a method the framework calls: an operation named `attach` stops its component mounting, `bind` removes binding, and a namespace named `close` breaks `with`. `list_operations` still lists them all. `clients/base.py` already avoids adding methods for this reason.
- **Evidence:**

  ```python
  class Prefixes(Resource[dict]):
      @operation.get("/prefixes")
      def list(self) -> dict: ...
  class Network(Namespace[dict]):
      @resource()
      def prefix(self) -> Prefixes: ...

  client(Network).c.prefix.list()  # raises: AttributeError | expected: GET /prefixes
  ```

- **Fix:** In both `__set_name__` methods, raise `DefinitionError` if the name exists on `BaseComponent` or `BaseClient`, or is one of their instance attributes. Renaming the attributes with an underscore would free the likelier names, but they are public. Test each reserved name.
- **Breaking:** Yes: a class that defines today would raise, though it cannot work.
- **Status:** closed

### I-011: `bind` accepts the parameters of an overridden operation

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `components/base.py`, `BaseComponent.declared_params`; used by `bind` and by `Mount.__get__`
- **Problem:** The walk reads every class in the MRO, so a declaration that a subclass replaced, or removed with `= None`, still counts. A stale or misspelt name is then accepted and does nothing, both in `bind` and as a mount's fixed value. `testing/inventory.py`, `declared_members`, already resolves overrides correctly.
- **Evidence:**

  ```python
  class Old(Namespace[dict]):
      @operation.get("/{old_id}")
      def get(self, old_id: str) -> dict: ...
  class New(Old):
      @operation.get("/{new_id}")
      def get(self, new_id: str) -> dict: ...

  print(sorted(New.declared_params()))  # actual: ['new_id', 'old_id'] | expected: ['new_id']
  ```

- **Fix:** Move `declared_members` below both callers and use it here. Test an override, a removal, and a mount fixing a stale name.
- **Breaking:** Yes: binding a name that did nothing raises.
- **Status:** closed

### I-012: `bind` fails or drops state for a component with its own `__init__`

- **Type:** design
- **Severity:** medium
- **Effort:** small
- **Where:** `components/base.py`, `BaseComponent.bind`; `mounts/mount.py`, `Mount.__get__`
- **Problem:** `bind` rebuilds the component with five positional arguments, while a mount calls it with none and then `attach`. A subclass whose `__init__` takes no arguments mounts and works until it is bound. One that passes arguments through loses anything set on the instance.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      def __init__(self):
          super().__init__()
          self.seen = []
      @operation.get("/{id}")
      def get(self) -> dict: ...

  client(Items).c.bind(id=1)  # raises: TypeError | expected: a bound copy
  ```

- **Fix:** Use `copy.copy(self)` and replace `bound` with a new dictionary. Say in the docs that a mounted component is rebuilt on each read, so state set on one does not last. Test both kinds of `__init__`.
- **Breaking:** No.
- **Status:** closed

### I-013: An operation declared on a client fails only when called

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `operations/declared.py`, `Operation.__set_name__` and `__get__`; `testing/definitions.py`, `check_operations`
- **Problem:** A small API invites `@operation.get("/ping")` on the client itself. The class defines, `list_operations` lists it and `check_operations` passes. The call then fails inside the framework with an error that explains nothing.
- **Evidence:**

  ```python
  class Api(Client):
      HOST = "https://api.test"
      @operation.get("/ping")
      def ping(self) -> dict: ...

  api = Api(transport=MockTransport(fallback=reply()))
  check_operations(api)
  api.ping()  # raises: AttributeError | expected: DefinitionError when the class is defined
  ```

- **Fix:** Raise `DefinitionError` in `__set_name__` when the owner is a client, saying to declare a `Namespace`. `operations` sits above `clients`, so it may import `BaseClient`. Test both modes.
- **Breaking:** No.
- **Status:** closed

### I-014: On Python 3.14, an operation named `list` breaks `list[...]` in its class

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `binding/hints.py`, `type_hints`; reached from `operations/base.py`, `resolve_response`
- **Problem:** Python 3.14 evaluates annotations late and in the class's scope, where `list` is by then the operation. `def list(self) -> list[Item]`, the natural name and type, raises a raw `TypeError` on the first call, for that operation and every other one in the class using `list[...]`. `type_hints` catches the error, then reads `__annotations__` again and raises it anyway. The same code works on 3.12, and on 3.14 with `from __future__ import annotations`. Python 3.12 has its own form of this: an operation declared after `list` fails while the class is defined.
- **Evidence:**

  ```python
  # Python 3.14, in a module without `from __future__ import annotations`
  class Items(Namespace[dict]):
      @operation.get("/")
      def list(self) -> list[dict]: ...

  client(Items, b"[]").c.list()  # raises: TypeError | expected: []
  ```

- **Fix:** On 3.14 read the annotations with `annotationlib` as strings and resolve them against the module, or raise `DefinitionError` naming the clash and the `__future__` import. Show the import in `docs/getting-started.md` and the README, whose examples name an operation `list` without it. Test in a module without it, which the current tests do not have.
- **Breaking:** No.
- **Status:** closed

### I-015: Client settings are not checked when the client is made

- **Type:** design
- **Severity:** medium
- **Effort:** medium
- **Where:** `clients/base.py`, `BaseClient.__init__`; `codecs/registry.py`, `find_codec`; `retry/budget.py`, `RetryBudget`
- **Problem:** A wrong setting surfaces late or never. `HOST = "api.test"` gives a `TransportError`, which a retry policy repeats. `ERRORS = {"404": Missing}` and `CODECS = {"Text/CSV": ...}` are ignored. `bound={"typo": 1}` is ignored, where `bind` refuses it. `auth="token"` and `adapter=StdlibAdapter` (the class) raise `AttributeError` or `TypeError` on the first call. `timeout=-1` and `RetryBudget(-1)` are accepted, while `RetryPolicy` checks its own values.
- **Evidence:**

  ```python
  class Missing(NotFoundError): ...
  print(client(HOST="api.test", ERRORS={"404": Missing}).host)  # actual: api.test | expected: ConfigurationError
  ```

- **Fix:** Check in `__init__`: the host has an `http` scheme and no query, `ERRORS` keys are integers and values are callable, `auth` has `apply`, `adapter` is an instance, and times are positive. Lower-case the `CODECS` keys. Raise `ConfigurationError`, with one parametrised test.
- **Breaking:** Yes: a client that was accepted may be refused.
- **Status:** closed

### I-016: Complete and relative URLs are treated differently by each method

- **Type:** design
- **Severity:** medium
- **Effort:** medium
- **Where:** `clients/base.py`, `BaseClient.url_for`; `components/base.py`, `BaseComponent.url_for`; `engine/requests.py`, `follow_call`
- **Problem:** `client.request` sends a complete URL and ignores `path_params` with it. `component.request` joins a complete URL to the host. A name in `path_params` that no placeholder uses is ignored, where `bind` raises. `client.follow` needs a complete URL, though a `next_page` string may be relative, so a link that works in a walk fails when followed by hand, as a `TransportError`. `docs/guides/models.md` states the `follow` limit, and proposal 008 left it for its own entry.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      PATH = "/items"

  api = client(Items)
  api.request("GET", "https://api.test/{id}", dict, path_params={"id": 1})
  print(api.transport.last.url)  # actual: https://api.test/{id} | expected: https://api.test/1
  api.c.request("GET", "https://api.test/items?page=2", dict)
  print(api.transport.last.url)  # actual: https://api.test/items/https://api.test/items?page=2 | expected: https://api.test/items?page=2
  api.follow("/items?page=2", dict)
  print(api.transport.last.url)  # actual: /items?page=2 | expected: https://api.test/items?page=2
  ```

- **Fix:** Give both `url_for` methods one rule: refuse unknown names, and either render or refuse `path_params` with a complete URL. Resolve a relative `follow` URL against the client's host. Test the three methods with the same table of URLs.
- **Breaking:** Yes: ignored names raise.
- **Status:** closed

### I-017: A body can be sent in a format its `Content-Type` does not name

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `engine/bodies.py`, `encode_body`
- **Problem:** With no codec for the media type, the body is written as JSON under the declared label, so a dictionary marked `application/yaml` or `application/octet-stream` is sent as JSON. XML refuses the same mistake. Text is always written as UTF-8, even where the media type names another charset, so the receiver reads the wrong characters.
- **Evidence:**

  ```python
  api = client()
  api.request("POST", "/x", dict, body={"a": 1}, media_type="application/yaml")
  print(api.transport.last.content)  # actual: b'{"a": 1}' | expected: RequestEncodingError
  api.request("POST", "/x", dict, body="\u00e9", media_type="text/plain; charset=latin-1")
  print(api.transport.last.content)  # actual: b'\xc3\xa9' | expected: b'\xe9'
  ```

- **Fix:** Use the adapter only for JSON and `+json`, and otherwise raise `RequestEncodingError` saying to pass bytes or add a codec. Read the charset from the media type. Test an unknown type, a vendor `+json` type and two charsets.
- **Breaking:** Yes: a mislabelled body now raises.
- **Status:** closed

### I-018: Multipart bodies accept values that cannot be sent

- **Type:** bug
- **Severity:** medium
- **Effort:** medium
- **Where:** `engine/bodies.py`, `encode_body` and `encode_part`
- **Problem:** Only text, numbers, dates and enums become fields. `None`, a `UUID`, a `Decimal`, a list or a mapping passes through and fails inside `httpx2` with a raw `AttributeError`. A model or a mapping that is not a `dict` becomes a file named `file`, and fails the same way. An API that takes several files under one name cannot be called.
- **Evidence:**

  ```python
  import httpx2, uuid
  pool = httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, json={})))
  api  = client(wire=HTTPXTransport(pool))
  api.request("POST", "/x", dict, body={"id": uuid.UUID(int=1)}, media_type="multipart/form-data")  # raises: AttributeError | expected: a field holding the id
  ```

- **Fix:** Give fields the same scalars as I-005, leave out `None`, turn a list into repeated parts (`files` becomes a sequence of pairs), read a model through the adapter, and raise `RequestEncodingError` for the rest. Test what reaches the wire for each.
- **Breaking:** Only the type of `Request.files`.
- **Status:** closed

### I-019: `bytes | None`, `str | None` and `Result[Stream]` are not understood

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `engine/responses.py`, `decode_body` and `is_stream`; `operations/base.py`, `plan_for`
- **Problem:** The framework's own return types are matched exactly. An empty response gives `None` for any type, so `bytes | None` is the accurate annotation, but it sends the body to the JSON adapter and a good download raises. `Response | None` and a bare `Result` fail too. `Result[Stream]` reads the whole body and then tries to parse it.
- **Evidence:**

  ```python
  class Files(Namespace[dict]):
      @operation.get("/logo")
      def logo(self) -> bytes | None: ...

  client(Files, b"\x89PNG", kind="image/png").c.logo()  # raises: ResponseDecodingError | expected: b'\x89PNG'
  ```

- **Fix:** Remove `None` from a union before matching. Refuse a bare `Result` and `Result[Stream]` in `plan_for` with `DefinitionError`, since a `Stream` already has `.response`. Test each form.
- **Breaking:** No.
- **Status:** closed

### I-020: `HTTPXTransport` ignores its options when it is given a client

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `transports/httpx.py`, `HTTPXTransport.__init__`; `transports/async_httpx.py`, `AsyncHTTPXTransport.__init__`
- **Problem:** `HTTPXTransport(pool, timeout=99, verify=False)` drops everything after the client. A caller who raised the timeout for slow calls still has HTTPX's five seconds. The docstring says options go to the new client, but nothing refuses them.
- **Evidence:**

  ```python
  import httpx2
  pool = httpx2.Client()
  print(HTTPXTransport(pool, timeout=99).client.timeout.read)  # actual: 5.0 | expected: ConfigurationError
  ```

- **Fix:** Default `timeout` to `None`, meaning 30 seconds for a new client, and raise `ConfigurationError` if a client comes with a timeout or any option. Test both transports.
- **Breaking:** Yes: a combination that was ignored raises.
- **Status:** closed

### I-021: A short timeout is reported as the deadline passing

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `engine/attempts.py`, `open_attempts`
- **Problem:** With a deadline set, any timeout on the last attempt raises `DeadlineExceededError` saying the call "did not finish within 60s", even if only a 20 ms attempt timeout passed. Whoever reads it raises the wrong setting, and code that handles a deadline runs when none passed.
- **Evidence:**

  ```python
  class Slow(MockTransport):
      def send(self, request): raise EndpointTimeoutError("timed out")

  client(wire=Slow(), timeout=0.02, deadline=60).request("GET", "/x", dict)  # raises: DeadlineExceededError | expected: EndpointTimeoutError
  ```

- **Fix:** Raise it only if the deadline has passed, or if the deadline and not `timeout` set the limit of the last attempt, which `limit_timeout` knows. Keep `test_reliability.py`'s cases and add one where the timeout is the shorter.
- **Breaking:** Yes: the error's class changes in this case.
- **Status:** closed

### I-022: A nested mount silently replaces a value already bound

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `mounts/mount.py`, `Mount.__get__`
- **Problem:** A mount merges its fixed values over what it inherits. If a caller binds `region` on a parent, or on the client, and a mount beneath fixes another, the call goes to the mount's region without an error. Binding the same name after the mount raises, as `docs/guides/components.md` promises.
- **Evidence:**

  ```python
  class Data(Resource[dict]):
      PATH = "/data/{region}"
      @operation.get("/")
      def get(self) -> dict: ...
  class Root(Namespace[dict]):
      @resource(region="us")
      def data(self) -> Data: ...

  api = client(Root)
  api.c.bind(region="eu").data.get()
  print(api.transport.last.path)  # actual: /data/us | expected: DefinitionError
  ```

- **Fix:** Compare each static with an inherited value of the same name, using `check_fixed`'s comparison, and raise `DefinitionError` if they differ. Test a parent's `bind`, the client's `bound`, and an equal value.
- **Breaking:** Yes: a conflicting value raises.
- **Status:** closed

### I-023: `AdapterRegistry` recurses for ever on a recursive `type` alias

- **Type:** bug
- **Severity:** medium
- **Effort:** small
- **Where:** `adapters/libraries.py`, `model_libraries`
- **Problem:** `type Json = dict[str, Json] | list[Json] | int` is the usual way to type free-form JSON. `StdlibAdapter` builds it. The registry opens the alias each time it meets it and never stops.
- **Evidence:**

  ```python
  type Json = dict[str, Json] | list[Json] | int
  print(StdlibAdapter().decode(b'{"a": [1]}', Json))  # actual: {'a': [1]} | expected: {'a': [1]}
  AdapterRegistry().decode(b'{"a": [1]}', Json)  # raises: RecursionError | expected: {'a': [1]}
  ```

- **Fix:** Carry the set of aliases already opened and stop at a repeat. Test a self-referring and a mutually referring pair.
- **Breaking:** No.
- **Status:** closed

### I-024: `StdlibAdapter` resolves a dataclass's annotations again for every object

- **Type:** performance
- **Severity:** medium
- **Effort:** small
- **Where:** `adapters/fields.py`, `member_types`; called by `adapters/structure.py`, `build_dataclass`
- **Problem:** `get_type_hints` runs once per object built, not once per class. Decoding 5,000 four-field objects took 222 ms, of which parsing the JSON was 3 ms. With `member_types` cached it took 80 ms. This is the default adapter, so every large listing pays it. Medians of nine runs on Python 3.14.
- **Evidence:**

  ```python
  from unittest.mock import patch
  import typing
  import endpoint.adapters.fields as fields
  @dataclass
  class Row: a: int

  with patch.object(fields, "get_type_hints", wraps=typing.get_type_hints) as resolve:
      StdlibAdapter().decode(b"[" + b",".join([b'{"a": 1}'] * 1000) + b"]", list[Row])
  print(resolve.call_count)  # actual: 1000 | expected: 1
  ```

- **Fix:** Cache on the class and its arguments with `lru_cache`, falling back when a target cannot be hashed, or keep the cache in a `WeakKeyDictionary` if classes made at run time matter. Test the call count.
- **Breaking:** No.
- **Status:** closed

### I-025: `MockTransport` accepts requests the real transport refuses

- **Type:** design
- **Severity:** medium
- **Effort:** medium
- **Where:** `testing/router.py`, `MockRouter.record` and `resolve`
- **Problem:** An SDK's tests can pass while every real call fails. The mock ignores the host, so a wrong `HOST` or a request to another origin still matches. It takes a header that is `None` or a number and multipart values that cannot be encoded. With a `fallback` it takes a URL with no scheme too.
- **Evidence:**

  ```python
  wire = MockTransport([Route.json("GET", "/x", {"a": 1})])
  api  = client(wire=wire, HOST="https://wrong.test")
  print(api.request("GET", "/x", dict, headers={"X-N": 5}))  # actual: {'a': 1} | expected: an error
  ```

- **Fix:** Refuse a URL without an `http` scheme and a header value that is not text. Let a route optionally name its host. I-015 and I-018 remove the other cases at their source. Test each.
- **Breaking:** Yes: a test that passed wrongly would fail.
- **Status:** closed

### I-026: A stream cannot be read by line or by event

- **Type:** missing feature
- **Severity:** medium
- **Effort:** medium
- **Where:** `messages/stream.py`, `Stream`; `messages/async_stream.py`, `AsyncStream`
- **Problem:** A stream yields raw chunks only. Newline-delimited JSON and server-sent events, which many current APIs use for streamed answers, need splitting across chunk boundaries and careful decoding. Every SDK has to write that, twice, for both modes.
- **Evidence:**

  ```python
  print([name for name in dir(Stream) if name[0] != "_"])  # actual: ['close', 'read'] | expected: a way to read lines
  ```

- **Fix:** Options: `iter_lines()` on both classes, leaving parsing to the SDK; typed items, such as `Stream[Event]`, decoded by the adapter; or a separate helper that takes any iterator of chunks. The first is small and does not rule out the second.
- **Breaking:** No.
- **Status:** closed

### I-027: There is no supported way to renew an expired token

- **Type:** missing feature
- **Severity:** medium
- **Effort:** large
- **Where:** `auth/base.py`, `Auth.apply`; `engine/hops.py`, `follow_hops`
- **Problem:** `apply` is synchronous and `docs/guides/authentication.md` says to do no I/O in it, so an OAuth client cannot fetch a token there, least of all in async mode. Nor can credentials react to a 401. The nearest thing is a retry policy that includes 401 and an `on_response` hook that changes the token, and the hook may not do I/O either. Two concurrent calls would also both renew it.
- **Evidence:**

  ```python
  import inspect
  print([n for n, _ in inspect.getmembers(Auth, inspect.isfunction) if n[0] != "_"])  # actual: ['apply'] | expected: a way to renew credentials
  ```

- **Fix:** Options: an optional `refresh(response)` that the engine runs as a step, awaited in async mode, before one repeat; an auth flow written as a generator, as HTTPX does; or a documented recipe that renews outside the call. Any of them has to settle locking, the retry budget and replayable bodies.
- **Breaking:** No, if the new method is optional.
- **Status:** closed

## Low

### I-028: `status=302` is not honoured when redirects are followed

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `engine/hops.py`, `follow_hops`
- **Problem:** An operation that declares a redirect as its success, for example to read a download link from `Location`, has it followed when the client sets `MAX_REDIRECTS`. It then fails because the final status is 200.
- **Evidence:**

  ```python
  class Files(Namespace[dict]):
      @operation.get("/file", status=302)
      def link(self) -> Response: ...

  def answer(request):
      if request.url.endswith("/file"):
          return Response(302, {"location": "https://api.test/final"}, b"", request)
      return Response(200, {}, b"", request)

  client(Files, wire=MockTransport(fallback=answer), MAX_REDIRECTS=3).c.link()  # raises: HTTPStatusError | expected: the 302 response
  ```

- **Fix:** Do not follow a response whose status `call.accepts` allows. Test 302 and 303.
- **Breaking:** No.
- **Status:** closed

### I-029: An unexpected success status does not say what was expected

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `errors/rules.py`, `response_error`; `operations/plan.py`, `RequestPlan.accepts`
- **Problem:** With `status=201`, a 200 raises a bare `HTTPStatusError` reading "returned 200". It looks like a failure of the library, not a mismatch with the declaration.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.post("/", status=201)
      def create(self) -> dict: ...

  client(Items).c.create()  # raises: HTTPStatusError: POST https://api.test/ returned 200 | expected: the same, ending "expected 201"
  ```

- **Fix:** Add the declared status to the message where the rejected status is a 2xx. Test the text.
- **Breaking:** No.
- **Status:** closed

### I-030: A walk whose next page is the first one fetches it twice

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `operations/base.py`, `BaseOperation.page_calls`; also `pagination/walk.py`, `paginate`, which cannot know the first token
- **Problem:** The first request is never recorded in the `PageGuard`. If `next_page` returns `{}`, or the API links a page to itself, the first page is requested and yielded a second time before `PaginationError`. Items are processed twice.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/", next_page=lambda page, sent: {})
      def list(self) -> dict: ...

  api, pages = client(Items), []
  try:
      for page in api.c.list.pages(): pages.append(page)
  except PaginationError: pass
  print(len(pages))  # actual: 2 | expected: 1
  ```

- **Fix:** Record the first request's token without counting it towards the limit a second time. Test a repeat of page one, and that `page_limit` still allows the same number.
- **Breaking:** No.
- **Status:** closed

### I-031: Errors from `next_page` are not Endpoint errors

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `operations/base.py`, `page_calls`; `operations/pages.py`, `url_call`
- **Problem:** A failure in `unwrap` becomes `ResponseValidationError`. One in `next_page` escapes as it is, so an unexpected page raises `KeyError`. A malformed link from the API raises a raw `ValueError` from `urljoin`, which `hops.py` and `Response.links` both handle. Returning a number raises a `TypeError` about mappings.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/", next_page=lambda page, sent: "http://[bad")
      def list(self) -> dict: ...

  list(client(Items).c.list.pages())  # raises: ValueError | expected: PaginationError
  ```

- **Fix:** Wrap what `next_page` raises, and a URL that cannot be joined, in `PaginationError` naming the operation, and keep Endpoint's own errors. Refuse other return types by name. Test the three cases.
- **Breaking:** Yes: the class of the error changes.
- **Status:** closed

### I-032: `paginate` follows an empty token

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `pagination/walk.py`, `paginate`; `pagination/async_walk.py`, `paginate_async`
- **Problem:** `next_page` treats an empty string as the end, and APIs do answer `"next": ""`. `paginate` stops only at `None`, so the same API makes one more request, for no page in particular.
- **Evidence:**

  ```python
  print(len(list(paginate(1, lambda page: "" if page == 1 else None, lambda token: 2))))  # actual: 2 | expected: 1
  ```

- **Fix:** Stop at `""` too, in both functions, and say so in the docstring. Test both.
- **Breaking:** Yes, for a token that is meant to be empty.
- **Status:** closed

### I-033: `lineage` means two things

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `components/base.py`, `BaseComponent.__init__` and `attach`
- **Problem:** `attach` takes the classes above the component and adds its own. `__init__` takes a tuple that already includes it. Passing the parents to `__init__`, as `attach` documents, silently drops the component's own `HOST`, `AUTH` and `ERRORS`. Endpoint's own calls are consistent, so only someone building a component by hand is affected.
- **Evidence:**

  ```python
  class Files(Namespace[dict]):
      HOST = "https://files.test"
  class Top(Namespace[dict]): ...

  print(Files(lineage=(Top,)).declared_host())  # actual: None | expected: https://files.test
  ```

- **Fix:** Give both the same meaning: the classes above. `bind` then passes `self.lineage[:-1]`, or copies the component as in I-012, which removes the need. Test the two paths together.
- **Breaking:** Yes, for direct construction with `lineage=`.
- **Status:** closed

### I-034: The blocking and awaited classes repeat their request logic

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `components/component.py` and `components/async_component.py`, `request`; `clients/client.py` and `clients/async_client.py`, `request` and `follow`
- **Problem:** The component methods differ in one line of code, the send. The six lines around it choose the host, the errors and the signing, and a fix to one copy can miss the other. The client methods repeat theirs too. No difference between the modes was found today: seven flows gave the same results and the same requests.
- **Evidence:**

  ```python
  import inspect
  from endpoint.components import SyncComponent, AsyncComponent
  body = lambda cls: inspect.getsource(cls.request).split('"""')[2].splitlines()
  print(sum(a != b for a, b in zip(body(SyncComponent), body(AsyncComponent))))  # actual: 1 | expected: 1, with the shared part written once
  ```

- **Fix:** Move the shared part into one method on `BaseComponent` that returns the runtime, the call and the errors. Do the same on `BaseClient`. Existing tests cover it.
- **Breaking:** No.
- **Status:** closed

### I-035: Some parameter names cannot be used

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `mounts/decorators.py`, `namespace` and `resource`; `binding/resolve.py`, `BOUND_PARAM_NAMES`
- **Problem:** A mount cannot fix a placeholder called `path`, a likely name in a files API, because the decorator's own parameter takes it. An operation's `cls` parameter is dropped without notice. A receiver not called `self` is treated as an argument.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/")
      def list(self, cls: str = "x") -> dict: ...

  client(Items).c.list(cls="card")  # raises: RequestValidationError | expected: ?cls=card
  ```

- **Fix:** Make the decorators' `path` positional-only, so `@namespace("/{path}", path="x")` works, and skip the first parameter by position instead of by name. Test the three names.
- **Breaking:** Yes: `@namespace(path=...)` is the documented form, so that part needs another name or an escape.
- **Status:** closed

### I-036: Two parameters may claim one wire name

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `binding/resolve.py`, `plan_binding`
- **Problem:** Two bodies are refused, but two parameters for one placeholder, query name or header are not. For a path the last one wins and the other is ignored. For a query both are sent. This is usually a copied alias.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/{id}")
      def get(self, a: Annotated[str, Path("id")], b: Annotated[str, Path("id")]) -> dict: ...

  api = client(Items)
  api.c.get("first", "second")
  print(api.transport.last.path)  # actual: /second | expected: DefinitionError
  ```

- **Fix:** Raise `DefinitionError` for a repeated location and wire name, comparing headers without regard to case. Test the three locations.
- **Breaking:** Yes: such a declaration raises.
- **Status:** closed

### I-037: Argument errors do not name the operation, and keyword-only is ignored

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `binding/plan.py`, `BindingPlan.arguments`; `binding/resolve.py`, `plan_binding`
- **Problem:** "operation takes 0 argument(s), 1 given" and "missing required argument(s): a" do not say which operation, and in a loop over several that costs time. Parameters after `*` can be passed by position, which a type checker refuses and which breaks callers when an SDK reorders them.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/")
      def list(self, *, limit: int = 1) -> dict: ...

  api = client(Items)
  api.c.list(9)
  print(api.transport.last.query)  # actual: (('limit', '9'),) | expected: RequestValidationError
  ```

- **Fix:** Keep the function's qualified name in `BindingPlan` and start each message with it. Leave keyword-only parameters out of `positional` and check keywords against all of them. Test both.
- **Breaking:** Yes, for calls by position.
- **Status:** closed

### I-038: `StdlibAdapter` lets a `TypeError` from `__post_init__` escape

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `adapters/structure.py`, `build_dataclass`
- **Problem:** Only `ValueError` becomes `ResponseValidationError`. This adapter does not check scalars, so a `__post_init__` that compares numbers can be given text, and that raises `TypeError`, not `ValueError`. The caller sees an unrelated error with no path to the field.
- **Evidence:**

  ```python
  @dataclass
  class Item:
      size: int
      def __post_init__(self):
          if self.size < 0: raise ValueError("negative")

  StdlibAdapter().decode(b'{"size": "3"}', Item)  # raises: TypeError | expected: ResponseValidationError
  ```

- **Fix:** Catch `TypeError` as well. Test both.
- **Breaking:** Yes: the class of the error changes.
- **Status:** closed

### I-039: `StdlibAdapter` refuses text for `int | None` but takes it for `int`

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `adapters/structure.py`, `build_union`
- **Problem:** The docs say a string arrives as a string where an `int` was declared. In a union, scalars are compared strictly, so it raises. XML and CSV values are all text, so a row with `size: int` works and one with `size: int | None` fails.
- **Evidence:**

  ```python
  @dataclass
  class Row: size: int | None

  client(body=b"size\r\n3\r\n", kind="text/csv").request("GET", "/x", list[Row])  # raises: ResponseValidationError | expected: Row(size='3'), as for int
  ```

- **Fix:** Where one member is left after removing `None`, build the value as that member. Unions of several stay strict. Otherwise document it. Test XML, CSV and JSON.
- **Breaking:** No: only a failure changes.
- **Status:** closed

### I-040: A union of dataclasses takes the first whose fields all have defaults

- **Type:** design
- **Severity:** low
- **Effort:** medium
- **Where:** `adapters/structure.py`, `build_union`
- **Problem:** Unknown keys are ignored, so a dataclass with only optional fields matches every object. For `Cat | Dog` a dog becomes an empty `Cat` and its data is lost. The rule "first that fits" is in a docstring only, not in the guide.
- **Evidence:**

  ```python
  @dataclass
  class Cat: meow: int = 0
  @dataclass
  class Dog: bark: int = 0

  print(StdlibAdapter().decode(b'{"bark": 3}', Cat | Dog))  # actual: Cat(meow=0) | expected: Dog(bark=3)
  ```

- **Fix:** Prefer the member that knows the most of the object's keys, and keep declaration order for a tie. At least describe the rule in `docs/guides/models.md`. Test overlapping and disjoint fields.
- **Breaking:** Yes, for unions that matched the wrong member.
- **Status:** closed

### I-041: `CSVCodec` lets `csv.Error` escape and gives extra cells a `None` key

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `codecs/csv_codec.py`, `CSVCodec.decode` and `encode`
- **Problem:** A cell over 131,072 characters raises `csv.Error`, which is not an Endpoint error. A row longer than the header puts its extra cells under the key `None`, which no model can name.
- **Evidence:**

  ```python
  print(CSVCodec().decode(b"a\r\n1,2\r\n"))  # actual: [{'a': '1', None: ['2']}] | expected: ResponseDecodingError
  CSVCodec().decode(b"a\r\n" + b"x" * 140_000)  # raises: Error | expected: ResponseDecodingError
  ```

- **Fix:** Catch `csv.Error` in both methods. Refuse a longer row, or drop the extra cells and say so. Do not change `csv.field_size_limit`, which is global. Test both.
- **Breaking:** Yes, for rows with extra cells.
- **Status:** closed

### I-042: A query API key is sent twice when a link already carries it

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `auth/api_key.py`, `ApiKeyAuth.apply`
- **Problem:** With `location="query"` the key is appended without looking at the URL. Some APIs put the caller's key in their next links and redirects. The request then carries it twice, which strict servers refuse.
- **Evidence:**

  ```python
  api = client(auth=ApiKeyAuth("K", "key", "query"))
  api.follow("https://api.test/items?page=2&key=K", dict)
  print(api.transport.last.query)  # actual: (('page', '2'), ('key', 'K'), ('key', 'K')) | expected: (('page', '2'), ('key', 'K'))
  ```

- **Fix:** Do not add the parameter if the URL's query already names it. Test a followed link, a `next_page` link and a redirect.
- **Breaking:** No.
- **Status:** closed

### I-043: `BasicAuth` accepts a username containing a colon

- **Type:** security
- **Severity:** low
- **Effort:** small
- **Where:** `auth/basic.py`, `BasicAuth`
- **Problem:** RFC 7617 forbids it, because the server splits at the first colon. `BasicAuth("a:b", "c")` signs in as `a` with the password `b:c`, and a part of the username is read as a password. The other two auth classes check their values.
- **Evidence:**

  ```python
  print(BasicAuth("a:b", "c").apply(Request("GET", "u")).headers == BasicAuth("a", "b:c").apply(Request("GET", "u")).headers)  # actual: True | expected: ConfigurationError
  ```

- **Fix:** Raise `ConfigurationError` in `__post_init__`, without showing the value. Test it, and that an empty password is still allowed, which some APIs need.
- **Breaking:** Yes: such a username raises.
- **Status:** closed

### I-044: An `on_request` observer can change the request

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `messages/request.py`, `Request`; `engine/hops.py`, `follow_hops`
- **Problem:** `docs/observers.md` says the request "cannot be changed". The dataclass is frozen, but `headers` is a plain dictionary, and a header added by an observer is sent. An SDK may come to rely on it, or a logging hook that removes a header may send a different request.
- **Evidence:**

  ```python
  api = client(on_request=lambda request: request.headers.update({"X-Added": "1"}))
  api.request("GET", "/x", dict)
  print(api.transport.last.headers)  # actual: {'X-Added': '1'} | expected: {}
  ```

- **Fix:** Wrap the mapping in `MappingProxyType` in `__post_init__`, on a copy. Check the custom `Auth` examples, which use `with_headers`. Test that writing raises.
- **Breaking:** Yes, for an observer that writes.
- **Status:** closed

### I-045: One call cannot switch off a client default

- **Type:** missing feature
- **Severity:** low
- **Effort:** medium
- **Where:** `messages/options.py`, `RequestOptions`; `messages/headers.py`, `merge_headers`; `engine/requests.py`, `build_call`
- **Problem:** `None` in `RequestOptions` means "use the client's", so a client with a timeout or a deadline cannot make one call without it. A default header or query parameter can be replaced but not removed, and a `None` header reaches `httpx2` as a raw `TypeError`. An application cannot make a copy of a client with other settings either.
- **Evidence:**

  ```python
  api = client(timeout=5)
  api.request("GET", "/x", dict, options=RequestOptions(timeout=None))
  print(api.transport.last.timeout)  # actual: 5 | expected: a way to ask for None
  ```

- **Fix:** Options: a sentinel default, so `None` means none; `None` header values that remove a header; or a `client.with_options(...)` that shares the transport and covers all of it.
- **Breaking:** The first option changes what an explicit `None` means.
- **Status:** closed

### I-046: A blocking cache stops the event loop of an `AsyncClient`

- **Type:** docs
- **Severity:** low
- **Effort:** small
- **Where:** `engine/drivers.py`, `run_async`; `docs/execution.md`, "Event loops"
- **Problem:** An `AsyncClient` accepts a blocking cache on purpose, and a test covers it. The page says "no blocking call runs inside an async path", but each cached `GET` then reads and writes SQLite on the loop. With a slow disk or a locked file every other task waits.
- **Evidence:**

  ```python
  import time
  class SlowCache(MemoryCache):
      def get(self, key): time.sleep(0.2); return super().get(key)
  class Api(AsyncClient): HOST = "https://api.test"

  async def ticks():
      count, api = 0, Api(transport=AsyncMockTransport(fallback=reply()), cache=SlowCache())
      call = asyncio.create_task(api.request("GET", "/x", dict))
      while not call.done(): count += 1; await asyncio.sleep(0.01)
      return count
  print(asyncio.run(ticks()) < 5)  # actual: True | expected: about 20 ticks
  ```

- **Fix:** Correct the page and say on `SQLiteCache` when to wrap it. Running it in a thread is possible, but costs more than most reads.
- **Breaking:** No.
- **Status:** closed

### I-047: The cache key leaves out the body of a `GET`

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `cache/keys.py`, `request_key`
- **Problem:** `docs/operations.md` allows a `GET` with a body, as search APIs use. Two different searches share a key, so the second sends the first one's ETag. A server that builds ETags from the URL or an index version answers 304, and the caller gets the first search's results. One that hashes the answer is unaffected.
- **Evidence:**

  ```python
  def answer(request):
      if "If-None-Match" in request.headers: return Response(304, {}, b"", request)
      return Response(200, {"etag": '"index-7"'}, request.content, request)

  api = client(wire=MockTransport(fallback=answer), cache=MemoryCache())
  api.request("GET", "/search", dict, body={"q": "a"})
  print(api.request("GET", "/search", dict, body={"q": "b"}))  # actual: {'q': 'a'} | expected: {'q': 'b'}
  ```

- **Fix:** Add the content to the digest. Test two bodies. Stored entries are missed once after the change.
- **Breaking:** No.
- **Status:** closed

### I-048: `Response.text()` keeps a byte order mark

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `messages/response.py`, `Response.text`
- **Problem:** The codecs strip it (`codecs/text.py`) and `text()` does not, so an operation returning `str` gives text whose first character is invisible and breaks a comparison or a parser.
- **Evidence:**

  ```python
  print(ascii(Response(200, content=b"\xef\xbb\xbfhi").text()))  # actual: '\ufeffhi' | expected: 'hi'
  ```

- **Fix:** Share the codecs' rule. `messages` is below `codecs`, so move it down. Test UTF-8 with and without a mark.
- **Breaking:** Yes, in that one character.
- **Status:** closed

### I-049: A closed lent client raises a raw `RuntimeError`

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `transports/httpx_messages.py`, `translate_errors`
- **Problem:** If the application closes the `httpx2.Client` it lent, a call raises `RuntimeError`, which `except EndpointError` misses. A closed Endpoint client raises `ConfigurationError`.
- **Evidence:**

  ```python
  import httpx2
  pool = httpx2.Client(); pool.close()
  client(wire=HTTPXTransport(pool)).request("GET", "/x", dict)  # raises: RuntimeError | expected: ConfigurationError
  ```

- **Fix:** Check `self.client.is_closed` before sending, in both transports, instead of catching every `RuntimeError`. Test `send` and `stream`.
- **Breaking:** No.
- **Status:** closed

### I-050: The namespace and resource rule is applied unevenly to mixins

- **Type:** design
- **Severity:** low
- **Effort:** small
- **Where:** `mounts/rules.py`, `check_mount`
- **Problem:** The rule is checked only against the class that holds the declaration. A plain mixin may not hold a `@namespace`, although a client would inherit it legally. It may hold a `@resource`, and a client that inherits one then works, which the rule forbids.
- **Evidence:**

  ```python
  class Leaf(Resource[dict]): ...
  class Mixin:
      @resource()
      def leaf(self) -> Leaf: ...
  class Api(Mixin, Client): HOST = "https://api.test"

  print(type(Api(transport=MockTransport()).leaf).__name__)  # actual: Leaf | expected: DefinitionError
  ```

- **Fix:** Skip the check for a class that is neither a client nor a component, and repeat it in `Mount.__get__`, where the real owner is known. Test both decorators on a mixin.
- **Breaking:** Yes: a resource on a client by way of a mixin raises.
- **Status:** closed

### I-051: `RateLimit` reads one set of header names

- **Type:** missing feature
- **Severity:** low
- **Effort:** small
- **Where:** `ratelimit/reading.py`, `RateLimit.read`; `ratelimit/tracker.py`, `RateLimitTracker`
- **Problem:** Only `x-ratelimit-*` is read. `RateLimitReset`, beside it, takes the names as settings. An API using the IETF draft's `ratelimit-remaining`, or a prefix of its own, reads as unknown, and an SDK cannot correct it without its own class.
- **Evidence:**

  ```python
  print(RateLimit.read(Response(200, {"ratelimit-remaining": "3"})).is_known)  # actual: False | expected: True, or a way to name the header
  ```

- **Fix:** Accept the three names as keyword arguments of `read` and of `RateLimitTracker`. Trying the unprefixed names by default is a separate choice. Test custom names.
- **Breaking:** No.
- **Status:** closed

### I-052: `endpoint.twin` can write code that does not run

- **Type:** bug
- **Severity:** low
- **Effort:** medium
- **Where:** `twin.py`, `REWRITES`, `write_twin` and `main`
- **Problem:** The rewrite is textual, which the docstring says, but some results are broken without a warning. A name such as `is_async` becomes the keyword `is`. `await asyncio.sleep(1)` becomes a coroutine that never runs. `aclose()` and a nested `Awaitable[list[int]]` are left as they are. Naming the same file twice overwrites the source. `--check` compares text, so it passes.
- **Evidence:**

  ```python
  from endpoint.twin import write_twin
  print(write_twin("is_async = await asyncio.sleep(1)", "aio.py").splitlines()[1])  # actual: is = asyncio.sleep(1) | expected: an error
  ```

- **Fix:** Refuse equal paths, run `ast.parse` on the output, and report any `asyncio.` or `aclose` left in it with its line. Exclude names that become keywords. Test each.
- **Breaking:** No.
- **Status:** closed

### I-053: An unclosed brace in a path is sent as text

- **Type:** bug
- **Severity:** low
- **Effort:** small
- **Where:** `messages/template.py`, `PathTemplate.parse`
- **Problem:** `{id-1}` is reported as malformed and `/items/{id` is not, because the pattern needs both braces. The request goes to `/items/%7Bid`, and `bind(id=...)` says there is no such parameter.
- **Evidence:**

  ```python
  api = client()
  api.request("GET", "/items/{id", dict)
  print(api.transport.last.path)  # actual: /items/{id | expected: DefinitionError
  ```

- **Fix:** After removing the valid placeholders, raise if `{` or `}` is left. Test each brace alone.
- **Breaking:** Yes, for a path with a literal brace.
- **Status:** closed

### I-054: Type checkers refuse a union as a `response`

- **Type:** typing
- **Severity:** low
- **Effort:** medium
- **Where:** `clients/client.py` and `clients/async_client.py`, `request` and `follow`; `components/component.py` and `components/async_component.py`, `request`
- **Problem:** The parameter is `type[T]`, which does not cover `int | str` or `Item | None`. The call works at run time, but mypy in strict mode reports `arg-type`, so an SDK has to ignore the line or lose the type.
- **Evidence:**

  ```python
  print(client(body=b"3").request("GET", "/x", int | None))  # actual: 3 | expected: 3
  # mypy --strict: incompatible type "UnionType | type[int]"; expected "type[int]"  [arg-type]
  ```

- **Fix:** Add an overload taking `Any` and returning `Any`, which accepts the call without a wrong type. `TypeForm` (PEP 747) is the full answer once both checkers support it. Add the case to `typecheck.py`.
- **Breaking:** No.
- **Status:** closed

### I-055: Several docstrings and one page describe behaviour that is not there

- **Type:** docs
- **Severity:** low
- **Effort:** small
- **Where:** `errors/configuration.py`, `errors/pagination.py`, `transports/__init__.py`, `binding/plan.py`, `adapters/pydantic.py`, `cache/sqlite.py`, `docs/operations.md`
- **Problem:** `DefinitionError` says it covers a placeholder no operation supplies, which raises `RequestValidationError`, and two operations with one name, which nothing detects. `PaginationError` says it is raised when a cursor is missing, which ends the walk. `transports/__init__.py` says a transport owns redirects, which the engine does. `BindingPlan` says it is built when the operation is declared, and it is built on first use. `PydanticAdapter` asks for `pydantic>=2`, and the package needs 2.4.2. `SQLiteCache.set` does not say that a `ttl` of zero keeps an entry for ever, as `MemoryCache.set` does. The argument table in `docs/operations.md` leaves out `unwrap` and `formats`.
- **Evidence:**

  ```python
  class Items(Namespace[dict]):
      @operation.get("/{id}")
      def get(self) -> dict: ...

  client(Items).c.get()  # raises: RequestValidationError | expected: DefinitionError, by its docstring
  ```

- **Fix:** Correct each text. No test is needed, though the argument table could be checked against `operation`'s signature.
- **Breaking:** No.
- **Status:** closed

## Coverage

All 153 modules were read in full. "Sound" means nothing worth logging was
found. An issue that spans modules is counted in each.

| Module | Result |
|---|---|
| `__init__.py` | Sound |
| `adapters/__init__.py` | Sound |
| `adapters/base.py` | Sound |
| `adapters/converter.py` | Sound |
| `adapters/dictionary.py` | Sound |
| `adapters/dumping.py` | Sound |
| `adapters/fields.py` | 2 issues: I-004, I-024 |
| `adapters/libraries.py` | 1 issue: I-023 |
| `adapters/mismatch.py` | Sound |
| `adapters/msgspec.py` | Sound |
| `adapters/parsing.py` | Sound |
| `adapters/pydantic.py` | 1 issue: I-055 |
| `adapters/registry.py` | Sound |
| `adapters/stdlib.py` | Sound |
| `adapters/structure.py` | 4 issues: I-024, I-038, I-039, I-040 |
| `auth/__init__.py` | Sound |
| `auth/api_key.py` | 1 issue: I-042 |
| `auth/base.py` | 1 issue: I-027 |
| `auth/basic.py` | 1 issue: I-043 |
| `auth/bearer.py` | Sound |
| `auth/none.py` | Sound |
| `binding/__init__.py` | Sound |
| `binding/argument.py` | Sound |
| `binding/generics.py` | Sound |
| `binding/hints.py` | 2 issues: I-003, I-014 |
| `binding/plan.py` | 2 issues: I-037, I-055 |
| `binding/resolve.py` | 5 issues: I-002, I-003, I-035, I-036, I-037 |
| `cache/__init__.py` | Sound |
| `cache/async_cache.py` | Sound |
| `cache/cache.py` | Sound |
| `cache/keys.py` | 1 issue: I-047 |
| `cache/memory.py` | Sound |
| `cache/sqlite.py` | 2 issues: I-046, I-055 |
| `clients/__init__.py` | Sound |
| `clients/async_client.py` | 2 issues: I-034, I-054 |
| `clients/base.py` | 3 issues: I-010, I-015, I-016 |
| `clients/client.py` | 2 issues: I-034, I-054 |
| `clients/options.py` | Sound |
| `codecs/__init__.py` | Sound |
| `codecs/base.py` | Sound |
| `codecs/csv_codec.py` | 1 issue: I-041 |
| `codecs/form_codec.py` | Sound |
| `codecs/registry.py` | 1 issue: I-015 |
| `codecs/text.py` | Sound |
| `codecs/xml_builder.py` | Sound |
| `codecs/xml_codec.py` | Sound |
| `components/__init__.py` | Sound |
| `components/async_component.py` | 2 issues: I-034, I-054 |
| `components/async_namespace.py` | Sound |
| `components/async_resource.py` | Sound |
| `components/base.py` | 5 issues: I-010, I-011, I-012, I-016, I-033 |
| `components/component.py` | 2 issues: I-034, I-054 |
| `components/declaration.py` | Sound |
| `components/namespace.py` | Sound |
| `components/resource.py` | Sound |
| `engine/__init__.py` | Sound |
| `engine/attempts.py` | 1 issue: I-021 |
| `engine/bodies.py` | 2 issues: I-017, I-018 |
| `engine/call.py` | Sound |
| `engine/drivers.py` | 1 issue: I-046 |
| `engine/entries.py` | Sound |
| `engine/exchange.py` | 1 issue: I-008 |
| `engine/failures.py` | Sound |
| `engine/hops.py` | 3 issues: I-027, I-028, I-044 |
| `engine/log.py` | Sound |
| `engine/observers.py` | Sound |
| `engine/reply.py` | Sound |
| `engine/requests.py` | 3 issues: I-001, I-016, I-045 |
| `engine/responses.py` | 1 issue: I-019 |
| `engine/runtime.py` | Sound |
| `engine/steps.py` | Sound |
| `errors/__init__.py` | Sound |
| `errors/base.py` | Sound |
| `errors/configuration.py` | 1 issue: I-055 |
| `errors/pagination.py` | 1 issue: I-055 |
| `errors/request.py` | Sound |
| `errors/response.py` | Sound |
| `errors/rules.py` | 2 issues: I-009, I-029 |
| `errors/status.py` | 1 issue: I-009 |
| `errors/transport.py` | Sound |
| `messages/__init__.py` | Sound |
| `messages/async_stream.py` | 1 issue: I-026 |
| `messages/headers.py` | 1 issue: I-045 |
| `messages/media.py` | Sound |
| `messages/method.py` | Sound |
| `messages/options.py` | 1 issue: I-045 |
| `messages/origins.py` | Sound |
| `messages/query.py` | 1 issue: I-005 |
| `messages/request.py` | 1 issue: I-044 |
| `messages/response.py` | 1 issue: I-048 |
| `messages/result.py` | Sound |
| `messages/segments.py` | 1 issue: I-005 |
| `messages/stream.py` | 1 issue: I-026 |
| `messages/template.py` | 2 issues: I-007, I-053 |
| `mounts/__init__.py` | Sound |
| `mounts/decorators.py` | 1 issue: I-035 |
| `mounts/mount.py` | 5 issues: I-010, I-011, I-012, I-022, I-050 |
| `mounts/rules.py` | 1 issue: I-050 |
| `operations/__init__.py` | Sound |
| `operations/arguments.py` | 1 issue: I-006 |
| `operations/async_paged_call.py` | Sound |
| `operations/awaited.py` | Sound |
| `operations/base.py` | 5 issues: I-010, I-014, I-019, I-030, I-031 |
| `operations/blocking.py` | Sound |
| `operations/declarator.py` | Sound |
| `operations/declared.py` | 1 issue: I-013 |
| `operations/decorators.py` | Sound |
| `operations/format.py` | Sound |
| `operations/item_page.py` | Sound |
| `operations/options.py` | Sound |
| `operations/paged_call.py` | Sound |
| `operations/pages.py` | 1 issue: I-031 |
| `operations/plan.py` | 1 issue: I-029 |
| `operations/results.py` | Sound |
| `pagination/__init__.py` | Sound |
| `pagination/async_walk.py` | 1 issue: I-032 |
| `pagination/guard.py` | 1 issue: I-030 |
| `pagination/walk.py` | 2 issues: I-030, I-032 |
| `params/__init__.py` | Sound |
| `params/base.py` | 1 issue: I-005 |
| `params/body.py` | Sound |
| `params/header.py` | Sound |
| `params/location.py` | Sound |
| `params/path.py` | Sound |
| `params/query.py` | Sound |
| `ratelimit/__init__.py` | Sound |
| `ratelimit/reading.py` | 1 issue: I-051 |
| `ratelimit/reset.py` | Sound |
| `ratelimit/tracker.py` | 1 issue: I-051 |
| `retry/__init__.py` | Sound |
| `retry/budget.py` | 1 issue: I-015 |
| `retry/policy.py` | Sound |
| `testing/__init__.py` | Sound |
| `testing/async_transport.py` | Sound |
| `testing/chunks.py` | Sound |
| `testing/definitions.py` | 1 issue: I-013 |
| `testing/inventory.py` | 1 issue: I-011 |
| `testing/manifest.py` | Sound |
| `testing/operation_info.py` | Sound |
| `testing/recorded_call.py` | Sound |
| `testing/route.py` | Sound |
| `testing/router.py` | 1 issue: I-025 |
| `testing/transport.py` | Sound |
| `transports/__init__.py` | 1 issue: I-055 |
| `transports/async_httpx.py` | 2 issues: I-020, I-049 |
| `transports/async_transport.py` | Sound |
| `transports/checks.py` | Sound |
| `transports/httpx.py` | 2 issues: I-020, I-049 |
| `transports/httpx_messages.py` | 1 issue: I-049 |
| `transports/log_filter.py` | Sound |
| `transports/sent_cookies.py` | Sound |
| `transports/transport.py` | Sound |
| `twin.py` | 1 issue: I-052 |
