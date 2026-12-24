# Module: clients.checks

- Stage: verified
- File: endpoint/src/endpoint/clients/checks.py

## clients.checks-01: A coroutine function is accepted where nothing will await it

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/clients/checks.py:72-88`. `check_auth`, lines 72-88; no check for `on_request`, `on_response` or `refresh` (`clients/base.py`)
- Files: `endpoint/src/endpoint/clients/checks.py`, `endpoint/src/endpoint/clients/base.py`, `endpoint/tests/test_renewal.py`, `endpoint/src/endpoint/clients/client.py`
- Depends: none
- Status: open
- Question: May a blocking client refuse an async `refresh`, `apply` or observer when it is created? Recommended: Yes. None of them can work there.
- Note: none

### Problem

From auth.base-E1 (this fault) and auth.renewable-E1 (this fault). An `async def on_request` is never run, so a spending cap that refuses by raising lets every request through, with only a `RuntimeWarning`. `docs/observers.md` shows that cap for `Scrydex`, which is an `AsyncClient`. An `async def apply` fails at the first call with a raw `AttributeError`. A blocking client with an async `refresh` fails only at the first 401. A type checker flags the observers (mypy `arg-type`), untyped users get no error.

### Evidence

```python
class Cap(Exception): pass
async def refuse(request): raise Cap("cap reached")

async def go():
    wire = AsyncMockTransport([Route.json("GET", "/x", {})])
    api  = AsyncClient("https://a.test", transport=wire, on_request=refuse)
    print(await api.request("GET", "/x", dict), wire.last.url)
asyncio.run(go())
# {} https://a.test/x        (RuntimeWarning: coroutine 'refuse' was never awaited)
```
The blocking `Client` does the same. auth.base-E1 (this fault) and auth.renewable-E1 (this fault) show the other two.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/clients/checks.py:71-89`:

```python

def check_auth(auth: object) -> None:
    """Raise if credentials are neither `None` nor an object to apply.

    Raises
    ------
    `ConfigurationError`
        If they have no `apply`, or are a class instead of an instance.
    """
    if auth is None:
        return
    if isinstance(auth, type) or not callable(getattr(auth, "apply", None)):
        # Not its value, which may be the token itself.
        kind = auth.__name__ if isinstance(auth, type) else type(auth).__name__
        raise ConfigurationError(
            f"auth= needs an object with an apply() method, such as "
            f"BearerAuth(token); got {kind}",
        )

```

### Context

- **Callers:** `check_auth` is used at `endpoint/src/endpoint/clients/base.py:142`; `RenewableAuth` is used at `endpoint/src/endpoint/engine/hops.py:109`, `endpoint/src/endpoint/engine/renewal.py:42`. Found by searching for the name.
- **Same fault elsewhere:** also reported as auth.base-E1, auth.renewable-E1, below.
- **Related findings:** components.base-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_renewal.py`.

**auth.base-E1, seen from `auth.base`: An `apply` that is async or returns nothing fails with a raw `AttributeError`**

`check_auth` only asks that `apply` is callable. An `async def apply` passes, and so does one that forgets `return`. The first call then fails with an error that does not name the auth object. `refresh` may be async, so an `AsyncClient` user may expect `apply` to be too. Nothing is sent, and a type checker rejects both.

Verdict: confirmed -- `AttributeError: 'coroutine' object has no attribute 'url'`; settled by clients.checks-01 for the async half

Verifier's note: With the clients.checks-01 change an async `apply` raises `ConfigurationError` when the client is made. An `apply` that forgets `return` still gives the raw `AttributeError`. Leave that: it cannot be seen before a call, and a type checker rejects it.

```python
class AsyncApply:
    async def apply(self, request): return request
Client(host="https://h.test", auth=AsyncApply(), transport=MockTransport(routes=[Route("GET", "/x", 200, {})])).request("GET", "/x", dict)
```
Output, both modes: `AttributeError: 'coroutine' object has no attribute 'url'` and `RuntimeWarning: coroutine 'AsyncApply.apply' was never awaited`. With a cache: `... has no attribute 'params'`. A forgotten `return` gives `'NoneType' object has no attribute 'url'`. A possible fix is to refuse `iscoroutinefunction(auth.apply)` in `check_auth`; not tested.

**auth.renewable-E1, seen from `auth.renewable`: A blocking client accepts an async `refresh` and fails at the first 401**

An async cache is refused when a blocking client is built. An async `refresh` is not. The mistake shows only when a token first expires, which may be in production.

Verdict: confirmed -- the client is built and the first 401 raises; settled by clients.checks-01

Verifier's note: With the clients.checks-01 change it raises `ConfigurationError` when the client is made. auth.renewable-01 changes only the last sentence of the `refresh` docstring in this module. No finding here touches that text, and it agrees with clients.checks-01, so there is no conflict.

```python
class AsyncRefresh:
    def apply(self, request): return request
    async def refresh(self, response): return True

c = Client(host="https://h.test", auth=AsyncRefresh(), transport=MockTransport(routes=[Route("GET", "/x", 401)]))
print("client built")
c.request("GET", "/x", dict)
```
Output: `client built`, then `ConfigurationError: AsyncRefresh.refresh() is a coroutine function, which a blocking client cannot await`. `Client.check_cache` in `clients/client.py` makes the same check early for `cache.get`. An early check would change `test_a_blocking_client_refuses_an_awaited_renewal`, which builds the client outside `pytest.raises`. Not tested.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Three changes to the fix.
(1) In `check_observer` also refuse `iscoroutinefunction(type(observer).__call__)`, which catches an object with `async def __call__`.
(2) In `check_auth`, test `iscoroutinefunction(apply)` after the class/`callable` test, not before: `auth=AsyncApply` (the class) otherwise reports "type.apply()".
(3) The existing test must change, but not as proposed: once the client is refused at construction, nothing reaches the check in `engine/renewal.py`. Give that test a plain `refresh` that returns a coroutine, and add the construction test separately:
```python
class Returning(AsyncToken):
    def refresh(self, response):
        return super().refresh(response)
```
Checked: `functools.partial` of an async function and `AsyncMock` are refused; `MagicMock`, `print`, a `partial` of `print` and a bound method pass. A sync decorator around an async function is still missed. No legitimate callable is refused: neither client ever awaits an observer or `apply`, and the async client keeps an async `refresh`. With this: 1628 passed, 1 skipped; ruff and mypy clean.

**First proposal:**

In `checks.py`, `from inspect import iscoroutinefunction`, export `check_observer`, and add:
```python
def check_observer(name: str, observer: object) -> None:
    """Raise if an observer is neither `None` nor a plain function.

    Raises
    ------
    `ConfigurationError`
        If it cannot be called, or must be awaited, which nothing does.
    """
    if observer is None:
        return
    if not callable(observer) or iscoroutinefunction(observer):
        raise ConfigurationError(
            f"{name}= needs a function written with def; it is called, "
            f"never awaited",
        )
```
and in `check_auth`, before the existing test:
```python
apply = getattr(auth, "apply", None)
if iscoroutinefunction(apply):
    raise ConfigurationError(
        f"{type(auth).__name__}.apply() is a coroutine function; it is "
        f"never awaited, so write it with def",
    )
if isinstance(auth, type) or not callable(apply):
```
In `base.py`, `from inspect import iscoroutinefunction`, import `check_observer`, and add:
```python
check_observer("on_request", on_request)          # after check_adapter
check_observer("on_response", on_response)
...
lock = asyncio.Lock() if sends_coroutine(self.transport) else None
if lock is None and iscoroutinefunction(getattr(auth, "refresh", None)):
    raise ConfigurationError(
        f"{type(auth).__name__}.refresh() is a coroutine function, "
        f"which a blocking client cannot await",
    )
```

**Trade-offs and behavior changes:**

These now raise when the client is made. An async observer that only logged did nothing before, but its client worked. An async `refresh` on a blocking client worked until a 401, so a client that never met one now fails. `test_a_blocking_client_refuses_an_awaited_renewal` must build the client inside `pytest.raises`; with that edit `tests` gave 1603 passed, 1 skipped (without it, that one test fails). `examples` 433 passed; ruff and mypy clean. An object with `async def __call__` is still not detected. The check in `engine/renewal.py` stays for a plain function that returns a coroutine. Runs once per client. No signature change. Independent of components.base-01, which removes `check_errors` and the `TYPE_CHECKING` block from this file.

### Test

```python
async def later(*args): ...

class AsyncApply:
    async def apply(self, request): ...

@pytest.mark.parametrize("options", [
    {"auth": AsyncApply()}, {"on_request": later}, {"on_response": later},
    {"on_response": 1},
])
def test_a_function_that_is_never_awaited_is_refused(mode, options):
    with pytest.raises(ConfigurationError):
        mode.library(mode.mock(), options)

def test_an_awaited_refresh_is_refused_when_a_blocking_client_is_made():
    class Token:
        def apply(self, request): return request
        async def refresh(self, response): return True
    with pytest.raises(ConfigurationError, match="cannot await"):
        BLOCKING.library(BLOCKING.mock(), {"auth": Token()})
    AWAITED.library(AWAITED.mock(), {"auth": Token()})
```

The hunt named no test file. `endpoint/tests/test_renewal.py` is where tests of this code are now.

### Verified

revised -- reproduced for both clients; `Scrydex`'s async client takes `on_request=budget.check`, so medium holds; the fix misses async `__call__`, names the wrong type for a class, and its test edit drops the only cover of the runtime check

## clients.checks-02: `cache=`, `retry=` and `CODECS` values are not checked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/clients/base.py:157-177`. no check; `clients/base.py` lines 157-177, `Client.check_cache`
- Files: `endpoint/src/endpoint/clients/base.py`, `endpoint/src/endpoint/clients/client.py`, `endpoint/src/endpoint/clients/checks.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From codecs.base-E2 (this fault) and cache.cache-E1 (this fault); `retry=` is the same gap. A class in place of an instance, or a wrong object, is accepted or fails with a raw error. `cache=MemoryCache` silently never caches. `adapter=` and `auth=` given as classes are refused at once.

### Evidence

Each on a `Client`, then one `GET`:
```
cache=MemoryCache            -> works, logs "the cache could not be read: TypeError", caches nothing
cache=object()               -> AttributeError 'object' object has no attribute 'get'
retry=3                      -> AttributeError 'int' object has no attribute 'budget'
retry=RetryPolicy            -> AttributeError 'member_descriptor' object has no attribute 'earn'
CODECS={"text/csv": CSVCodec} -> accepted (codecs.base-E2 (this fault) shows the raw error on use)
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/clients/base.py:156-178`:

```python

        codecs = {
            media.lower(): codec
            for media, codec in merge_declared(kind, "CODECS").items()
        }

        self.host      = host
        self.closed    = False
        self.transport = self.check_transport(chosen)
        self.bound: dict[str, object] = dict(bound or {})

        lock = asyncio.Lock() if sends_coroutine(self.transport) else None

        self.runtime = Runtime(
            transport          = self.transport,
            base_url           = self.host,
            adapter            = adapter,
            auth               = auth,
            headers            = merge_headers(declared, headers or {}),
            query_params       = tuple(defaults.items()),
            timeout            = timeout,
            cache              = self.check_cache(cache),
            on_response        = on_response,
```

### Context

- **Callers:** `Client` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as cache.cache-E1, codecs.base-E2, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_binding.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_generics.py`.

**cache.cache-E1, seen from `cache.cache`: A cache that is not a cache object is accepted, or fails with a raw error**

`cache=MemoryCache`, the class without `()`, is accepted by both clients. Every call then logs "the cache could not be read: TypeError" and nothing is cached. `Client(cache=object())` raises a bare `AttributeError`, not `ConfigurationError`. I-015 made client settings checked, but this one is not.

Verdict: confirmed -- reproduced for `MemoryCache` and `object()` on both clients; settled by clients.checks-02

Verifier's note: With the clients.checks-02 change all four cases raise `ConfigurationError` when the client is made.

```python
for c in (MemoryCache, object()):
    for K in (Client, AsyncClient):
        K("https://a.test", cache=c)
```
```
Client MemoryCache -> accepted
AsyncClient MemoryCache -> accepted
Client AttributeError 'object' object has no attribute 'get'
AsyncClient object() -> accepted
```

**codecs.base-E2, seen from `codecs.base`: `CODECS` values are not checked when the client is made**

`CODECS = {"text/csv": CSVCodec}` (the class, not an instance) builds a client. The first call then raises a raw `AttributeError` or `TypeError`. `adapter=` and `auth=` given as a class raise `ConfigurationError` at once (`check_adapter`, `check_auth`). I-015 fixed those and the `CODECS` key case, but not the values. `isinstance(CSVCodec, Codec)` is `True`, so a check must test `isinstance(codec, type)` first, as `check_adapter` does.

Verdict: confirmed -- the codec class is accepted today; clients.checks-02 refuses it when the client is made (its test run here)

class Api(Client):
        HOST = "https://api.test"
        CODECS = {"text/csv": CSVCodec}

    t = MockTransport([Route("GET", "/x", content=b"a\n1\n",
                             headers={"Content-Type": "text/csv"})])
    Api(transport=t)                                # <Api https://api.test open>
    Api(transport=t).request("GET", "/x", dict)     # AttributeError: 'NoneType' object has no attribute 'decode'
    # sending [{"a": 1}] as text/csv                # TypeError: CSVCodec.encode() missing 1 required positional argument: 'value'

### Fix

**Decided when all findings were combined. This wins over the rest:**

- In clients.checks-02, `check_cache` runs before the new check.
- transports.checks-01 and clients.checks-02. Chosen: Two separate checks. Why: `transports` sits below `clients` and cannot import from it.

**The verifier's correction. It wins over the first proposal below:**

Check only codecs that are set:
```python
for media, codec in merge_declared(type(self), "CODECS").items():
    if codec is not None:  # None switches a built-in codec off.
        check_object(f"CODECS[{media!r}]", codec, ("decode", "encode"))
```
Keep the order of the fix and its `client.py` edit: `check_cache` must run first, or `test_a_blocking_client_refuses_an_awaited_cache` fails (tried). `retry=False` and `cache=False` are no working inputs lost. A codec with only `decode` is refused, as the trade-off says.

**First proposal:**

One helper in `checks.py`, exported:
```python
def check_object(setting: str, value: object, methods: tuple[str, ...]) -> None:
    """Raise if a setting is a class, or an object without its methods.

    Raises
    ------
    `ConfigurationError`
        If it is either.
    """
    if isinstance(value, type):
        raise ConfigurationError(
            f"{setting} was given the class {value.__name__}; pass an instance",
        )
    for name in methods:
        if not callable(getattr(value, name, None)):
            raise ConfigurationError(
                f"{setting} was given {type(value).__name__}, which has no "
                f"{name}()",
            )
```
In `base.py`, after `check_adapter(adapter)`:
```python
if retry is not None:
    check_object("retry=", retry, ("next_delay", "should_retry_error"))
cache = self.check_cache(cache)
if cache is not None:
    check_object("cache=", cache, ("get", "set"))
for media, codec in merge_declared(type(self), "CODECS").items():
    check_object(f"CODECS[{media!r}]", codec, ("decode", "encode"))
```
pass `cache = cache` to `Runtime`, and in `client.py` let the existing test survive an object with no `get`:
```python
if cache is not None and iscoroutinefunction(getattr(cache, "get", None)):
```

**Trade-offs and behavior changes:**

These now raise when the client is made. A cache with only `get` and `set` is still accepted, as the engine calls no other method. A codec with only one of `decode` and `encode` is now refused, though the `Codec` protocol asks for both. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean. Runs once per client.

### Test

```python
@pytest.mark.parametrize("attributes, options", [
    ({}, {"cache": MemoryCache}), ({}, {"cache": object()}),
    ({}, {"retry": RetryPolicy}), ({}, {"retry": 3}),
    ({"CODECS": {"text/csv": CSVCodec}}, {}), ({"CODECS": {"text/csv": "csv"}}, {}),
])
def test_an_object_of_the_wrong_shape_is_refused(mode, attributes, options):
    with pytest.raises(ConfigurationError):
        mode.library(mode.mock(), options, **attributes)
```

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

revised -- reproduced for all five; as written it also refuses `CODECS = {"text/csv": None}`, which works today and switches a built-in codec off

## clients.checks-03: `check_host` accepts a bad port and stray spaces

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/clients/checks.py:26-49`. `check_host`, lines 26-49
- Files: `endpoint/src/endpoint/clients/checks.py`, `endpoint/tests/test_client.py`
- Depends: messages.origins-01
- Status: open
- Question: none
- Note: none

### Problem

A host read from a file or environment variable with a trailing newline or space is accepted. I-015 promises to refuse a setting that could never work. The newline and a bad port fail at each call (and a retry policy may repeat a transport failure); a space is sent as `%20` inside the host name.

### Evidence

Through `HTTPXTransport` over `httpx2.MockTransport`:
```
'https://a.test\n'    -> accepted; call: RequestValidationError Invalid non-printable ASCII character
'https://a.test '     -> accepted; wire https://a.test%20/x
'https://a.test:abc'  -> accepted; call: RequestValidationError Invalid port: 'abc'
'https://a.test:99999'-> accepted; wire https://a.test:99999/x
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/clients/checks.py:25-50`:

```python

def check_host(host: str) -> str:
    """Return a client's host without its trailing slash.

    Raises
    ------
    `ConfigurationError`
        If it is not an ``http`` or ``https`` URL, or has a query or a
        fragment.
    """
    shown = hide_credentials(host)
    try:
        split = urlsplit(host)
    except ValueError:
        split = None
    if split is None or not is_complete(host) or not split.hostname:
        raise ConfigurationError(
            f"host {shown!r} is not a URL such as https://api.example.com",
        )
    if "?" in host or "#" in host:
        raise ConfigurationError(
            f"host {shown!r} has a query or a fragment; set QUERY_PARAMS or "
            f"params= instead",
        )
    return host.rstrip("/")

```

### Context

- **Callers:** `check_host` is used at `endpoint/src/endpoint/clients/base.py:138`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- clients.checks-03 needs messages.origins-01 (phase 2), or its message prints a password.

**The verifier's correction. It wins over the first proposal below:**

Apply messages.origins-01 (with its corrected pattern) first or together. The fix itself is right: the error is raised outside the `except`, so the `ValueError` naming the port is not chained.

**First proposal:**

```python
try:
    split = urlsplit(host)
    split.port  # Raises where it is not a number up to 65535.
except ValueError:
    split = None
spaced = host != host.strip() or not host.isprintable()
if (split is None or spaced or " " in split.netloc
        or not is_complete(host) or not split.hostname):
```

**Trade-offs and behavior changes:**

These hosts now raise. A custom transport that accepted one would be refused. A space inside a path prefix is still accepted and encoded. A leading space was already refused. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.

### Test

```python
@pytest.mark.parametrize("host", [
    "https://a.test:abc", "https://a.test:99999", "https://a .test",
    "https://a.test ", "https://a.test\n", "https://a.test/v1 ",
])
def test_a_host_that_cannot_be_reached_is_refused(mode, host):
    with pytest.raises(ConfigurationError, match="not a URL"):
        mode.library(mode.mock(), {"host": host})
```

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

revised -- hosts reproduced; the new refusal of `https://u:SEC/RET@a.test` prints the password, since `hide_credentials` does not hide it

## clients.checks-04: Three promises of the checks are untested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/clients/checks.py:35`, `endpoint/src/endpoint/clients/checks.py:49`, `endpoint/src/endpoint/clients/checks.py:104`. `check_host` lines 35 and 49; `check_adapter` line 104
- Files: `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The suite passes if the trailing slash is kept, if a refused host's password appears in the error, or if only one of `decode` and `encode` is required.

### Evidence

Mutations 27, 32, 38 and 39.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 27 | 49 | trailing slash kept | tests | survived | clients.checks-04 |
| 32 | 35 | error shows the password | tests | survived | clients.checks-04 |
| 38 | 104 | `encode` not required | tests | survived | clients.checks-04 |
| 39 | 104 | `decode` not required | tests | survived | clients.checks-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/clients/checks.py:34-36`:

```python
    """
    shown = hide_credentials(host)
    try:
```

`endpoint/src/endpoint/clients/checks.py:48-50`:

```python
        )
    return host.rstrip("/")

```

`endpoint/src/endpoint/clients/checks.py:103-105`:

```python
        )
    for name in ("decode", "encode"):
        if not callable(getattr(adapter, name, None)):
```

### Context

- **Callers:** `check_host` is used at `endpoint/src/endpoint/clients/base.py:138`; `check_adapter` is used at `endpoint/src/endpoint/clients/base.py:143`. Found by searching for the name.

### Fix

Add:
```python
def test_a_hosts_trailing_slash_is_dropped():
    assert BLOCKING.library(BLOCKING.mock(), {"host": f"{HOST}/"}).host == HOST

def test_a_refused_host_does_not_show_its_password():
    with pytest.raises(ConfigurationError) as caught:
        BLOCKING.library(BLOCKING.mock(), {"host": "ftp://me:s3cret@a.test"})
    assert "s3cret" not in str(caught.value)

@pytest.mark.parametrize("name", ["decode", "encode"])
def test_half_an_adapter_is_refused(name):
    half = type("Half", (), {name: lambda self, *args: None})()
    with pytest.raises(ConfigurationError, match="not an adapter"):
        BLOCKING.library(BLOCKING.mock(), {"adapter": half})
```

**Trade-offs and behavior changes:**

None. Tests only; they pass on the unchanged source.

### Test

The tests above; they fail on all four mutations.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

confirmed -- mutations 27, 32, 38 and 39; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source

## Considered

- auth.base-E1 (now clients.checks-01), the "returns nothing" half: an `apply` that forgets `return` cannot be seen when the client is made. A type checker rejects it.
- components.base-01 moves `check_errors` to `errors/rules.py`. The move is right: it needs only `errors`, and `components` may not import `clients`. Rows 33 and 34 then belong with the moved function.
- `check_seconds` takes `True` and `math.inf`. `inf` is documented as "no limit"; `True` is not a plausible slip.
- `check_auth` does not show the value, since it may be the token.
- `check_adapter` keeps its own message ("is not an adapter") rather than using `check_object` from clients.checks-02, which would lose the `ADAPTER` hint.

Every mutation tried is in `../original/modules/clients.checks.md`.

## Minor

- none

## Unproven

- none
