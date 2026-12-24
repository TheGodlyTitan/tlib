# Module: components.base

- Stage: verified
- File: endpoint/src/endpoint/components/base.py

## components.base-01: A component's `ERRORS` is not checked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/components/base.py:66`, `endpoint/src/endpoint/components/base.py:262`. `BaseComponent.ERRORS`, line 66; `error_map`, line 262
- Files: `endpoint/src/endpoint/components/base.py`, `endpoint/src/endpoint/clients/checks.py`, `endpoint/src/endpoint/errors/rules.py`, `endpoint/src/endpoint/clients/base.py`, `endpoint/tests/test_binding.py`, `endpoint/src/endpoint/errors/__init__.py`, `endpoint/tests/public_interface.txt`
- Depends: none
- Status: open
- Question: May `check_errors` become a public name in `endpoint.errors`? Recommended: Yes. Components and operations need it, and the layers allow no private place.
- Note: none

### Problem

From errors.rules-E1 (now operations.base-02), the `ERRORS` half (operations.base-02 has `errors=`). A client's map is checked (I-015); a component's is not. A text key never matches, so the SDK's own exception is silently not raised. A value that is not callable raises a bare `TypeError` at the first matching response. Low: mypy rejects both, and no example does it.

### Evidence

Probe on the unchanged source, for a `Namespace` with the map, against a 404:
```
ERRORS={'404': Missing} op      !! NotFoundError GET https://api.test/t/1 returned 404
ERRORS={'404': Missing} request !! NotFoundError GET https://api.test/t/1 returned 404
ERRORS={404: 'Missing'} op      !! TypeError 'str' object is not callable
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/components/base.py:65-67`:

```python
    MODEL:  ClassVar[Any]                     = None
    ERRORS: ClassVar[Mapping[int, ErrorRule]] = {}
    AUTH:   ClassVar[bool | None]             = None
```

`endpoint/src/endpoint/components/base.py:261-263`:

```python
    @classmethod
    def error_map(cls) -> dict[int, ErrorRule]:
        """Return the status overrides this class declares itself.
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.rules-E1, below.
- **Related findings:** errors.rules-01, operations.base-02.

**errors.rules-E1, seen from `errors.rules`: Error maps on a component or an operation are not checked**

I-015 made `ERRORS = {"404": Missing}` on a client raise `ConfigurationError`. The same map on a `Namespace` or `Resource`, or in `errors=` of an operation, is accepted and never matches, so the SDK's own exception is silently not raised. A value that is not callable is also accepted there, and the first matching response raises a bare `TypeError`. `check_errors` is called only from `clients/base.py` line 141. This is an incomplete fix of I-015.

Verdict: revised -- reproduced on 3.12 and 3.14, but low: mypy refuses a text key, and no example has one. Covered in two parts

Same output on Python 3.12 and 3.14:
```python
from endpoint import Client, Namespace, namespace, operation, NotFoundError, HTTPStatusError
from endpoint.testing import MockTransport, Route

class Missing(NotFoundError): ...

class Things(Namespace[dict]):
    ERRORS = {"404": Missing}
    @operation.get("/")
    def one(self) -> dict: ...
    @operation.get("/", errors={"404": Missing})
    def two(self) -> dict: ...

class Api(Client):
    HOST = "https://api.test"
    @namespace("/things")
    def things(self) -> Things: ...

t = MockTransport([Route.json("GET", "/things", {}, 404)])
api = Api(transport=t)
for name in ("one", "two"):
    try: getattr(api.things, name)()
    except HTTPStatusError as e: print(name, type(e).__name__, e)

class Bad(Things):
    ERRORS = {404: "missing"}

class Api2(Client):
    HOST = "https://api.test"
    @namespace("/things")
    def things(self) -> Bad: ...

try: Api2(transport=t).things.one()
except Exception as e: print(type(e).__name__, e)
```
```
one NotFoundError GET https://api.test/things returned 404
two NotFoundError GET https://api.test/things returned 404
TypeError 'str' object is not callable
```

### Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.base-02 needs components.base-01 (phase 7).
- operations.base-02 and components.base-01. Chosen: `check_errors` moves to `errors/rules.py`. Why: `components` and `operations` may not import `clients`.

**The verifier's correction. It wins over the first proposal below:**

Only for combining: operations.base-02 imports `check_errors` from `endpoint.errors` and drops its export from `endpoint.clients`.

**First proposal:**

`clients` and `components` share a layer, so `components` may not import from `clients` (`tests/test_layers.py`). Move `check_errors` unchanged from `clients/checks.py` to `errors/rules.py`, export it from `endpoint.errors`, and import it from there in `clients/base.py`. Drop it, and the then unused `TYPE_CHECKING` block, from `clients/checks.py`. In `BaseComponent`:
```python
def __init_subclass__(cls, **kwargs: object) -> None:
    """Refuse a class setting that could never work."""
    super().__init_subclass__(**kwargs)
    check_errors(cls.error_map())
```
`error_map()` covers a map from a mixin too.

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass (layer and public interface tests included). A bad map now raises `ConfigurationError` when the class is defined, so an SDK with a dead entry stops importing. `HTTPStatus` keys, function rules and `ERRORS = None` are still accepted. `endpoint`'s top-level names do not change; `endpoint.errors` gains `check_errors`. operations.base-02 should then import it from `endpoint.errors` instead of exporting it from `clients`.

### Test

```python
with pytest.raises(ConfigurationError, match="integer"):
    type("T", (Namespace,), {"ERRORS": {"404": NotFoundError}})
with pytest.raises(ConfigurationError, match="neither"):
    type("T", (Namespace,), {"ERRORS": {404: "Missing"}})
```
Fails before the fix, passes after.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; the move and the hook pass the suite, ruff, mypy and pyright, with errors.rules-01/-02, and make no import cycle

## components.base-02: A component's `HOST` is not checked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/components/base.py:68`, `endpoint/src/endpoint/components/base.py:232`. `BaseComponent.HOST`, line 68; `_direct_call`, line 232
- Files: `endpoint/src/endpoint/components/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A client's host is checked (`check_host`); a component's is not. With a query, the path is appended inside the query and the request goes out, with the credential. With `""`, a declared call uses the client's host with the credential, but `request` on the same component silently drops it. Without a scheme, nothing fails until a call. Low: a wrong `HOST` is rare and no example has one.

### Evidence

`Namespace` with `PATH = "/t"`, client with `BearerAuth`, `MockTransport`. `op` is a declared `get`, `request` is `component.request("GET", "/1", dict)`:
```
HOST='https://uploads.test?k=1'  sent: [('https://uploads.test?k=1/t/1', ['Authorization']), (same)]
HOST=''                          sent: [('https://api.test/t/1', ['Authorization']), ('https://api.test/t/1', [])]
HOST='uploads.test'  ConfigurationError 'uploads.test/t/1' does not start with http:// or https://  (at the call)
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/components/base.py:67-69`:

```python
    AUTH:   ClassVar[bool | None]             = None
    HOST:   ClassVar[str | None]              = None

```

`endpoint/src/endpoint/components/base.py:231-233`:

```python
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        errors  = self.merged_errors()
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.
- **Related findings:** components.base-01.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- components.base-02 still accepts `https://` as a `HOST`, which the client refuses. Say so in its docstring or move the host check beside `check_errors`.

**First proposal:**

In the `__init_subclass__` of components.base-01 (import `hide_credentials` from `endpoint.messages`):
```python
host = cls.HOST
if host is not None and (
    not is_complete(host) or "?" in host or "#" in host
):
    raise ConfigurationError(
        f"{cls.__name__}.HOST {hide_credentials(host)!r} is not a URL "
        f"such as https://api.example.com, without a query",
    )
```

**Trade-offs and behavior changes:**

Tested alone (with its own hook): 1603 passed, 1 skipped; ruff and mypy pass. `HOST` with `""`, a query, a fragment or no scheme now raises at class definition. An upper-case scheme and a path prefix are still accepted. A custom transport that accepted a host without a scheme would be refused. `"https://"` alone is still accepted, though a client refuses it.

### Test

```python
@pytest.mark.parametrize("host", ["", "files.test", "https://files.test?k=1"])
def test_a_components_host_is_checked(host):
    with pytest.raises(ConfigurationError, match="HOST"):
        type("T", (Namespace,), {"HOST": host})
```
Fails before the fix, passes after.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; fix and test pass on 3.12 and 3.14, alone and with components.base-01; `"https://"` and `"https://[::1"` stay accepted

## components.base-03: `bind` gives an unnamed error for a refused value of a fixed name

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/components/base.py:140`. `bind`, line 140
- Files: `endpoint/src/endpoint/components/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From messages.segments-E1 (this fault). `bind(kind=None)`, `""` or `".."` on a name the mount fixed raises `RequestValidationError` from `same_segment`. It does not name the parameter. The docstring says `DefinitionError`.

### Evidence

Mount `namespace(kind="x")` on `PATH = "/t/{kind}"`:
```
bind(kind='y')  !! DefinitionError F.kind is fixed to 'x' by its mount and cannot be bound to 'y'
bind(kind=None) !! RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
bind(kind='')   !! RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/components/base.py:139-141`:

```python
        for name in self.fixed & set(params):
            if not same_segment(params[name], self.bound[name]):
                raise DefinitionError(
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.segments-E1, below.
- **Related findings:** messages.segments-02.

**messages.segments-E1, seen from `messages.segments`: `bind` gives an unnamed `RequestValidationError` for a refused value of a fixed parameter**

`BaseComponent.bind` calls `same_segment` on a fixed name. `bind(kind=None)` or `bind(kind="")` raises `RequestValidationError` that does not name the parameter. The docstring says `bind` raises `DefinitionError` for a fixed parameter bound to another value.

Verdict: confirmed -- covered by components.base-03

With the mount from 02:
```
api.items.bind(kind=None)
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.bind(kind="")
  RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

### Fix

Import `RequestValidationError` from `endpoint.errors`, then:
```python
for name in self.fixed & set(params):
    try:
        same = same_segment(params[name], self.bound[name])
    except RequestValidationError:
        same = False
    if not same:
        raise DefinitionError(...)  # unchanged
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only fixed names with a value that has no path text change, from `RequestValidationError` to `DefinitionError`. Code catching the former around `bind` would miss it. `request` is not changed (messages.segments-02).

### Test

```python
# api mounts PATH = "/{kind}" with namespace(kind="x")
for value in (None, "", ".."):
    with pytest.raises(DefinitionError, match="kind is fixed"):
        api.items.bind(kind=value)
```
Fails before the fix, passes after.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; applied with messages.segments-02 for the first time: no conflict, `bind` raises DefinitionError and `request` names the parameter

## components.base-04: Nothing tests that `request` on a component with its own `HOST` sends credentials

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/components/base.py:232`. `_direct_call`, line 232
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Without the scoped runtime, the component's host counts as another origin, so `request` sends no credential. `HOST` promises the opposite. The suite passes.

### Evidence

Mutation row 17.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 17 | 232 | `_direct_call` does not scope the runtime to `HOST` | `tests` | survived | base-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/components/base.py:231-233`:

```python
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        errors  = self.merged_errors()
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.

### Fix

Add to `tests`. These tests are in one new file. On the unchanged source they pass on 3.12 and 3.14, and ruff passes. Each mutation below was run against them and fails.
```python
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from library import serve  # tests/library.py

class Missing(NotFoundError): ...
class Gone(NotFoundError): ...

def test_a_component_with_a_host_of_its_own_still_sends_credentials():
  class Uploads(Namespace):
      HOST = "https://files.test"

  api = serve(Uploads, auth=BearerAuth("secret"))
  api.c.request("GET", "/a", None)
  assert api.transport.last.headers["Authorization"] == "Bearer secret"
```

**Trade-offs and behavior changes:**

None. A test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- mutation 17 passes the full `tests` folder and fails the test

## components.base-05: Nothing tests that the nearest `HOST`, `AUTH` and `ERRORS` win

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/components/base.py:242`, `endpoint/src/endpoint/components/base.py:249`, `endpoint/src/endpoint/components/base.py:257`. `declared_host` line 242, `sends_auth` line 249, `merged_errors` line 257
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`docs/guides/components.md` says "The nearest declaration wins". Making the outermost win in any of the three passes the suite. A nested component would then send to the wrong host, drop or add credentials, or raise its parent's exception.

### Evidence

Mutation rows 22, 23 and 26.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 22 | 242 | outermost `HOST` wins | `tests` | survived | base-05 |
| 23 | 249 | outermost `AUTH` wins | `tests` | survived | base-05 |
| 26 | 257 | outermost component's `ERRORS` wins | `tests` | survived | base-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/components/base.py:241-243`:

```python
        """Return the nearest `HOST` declared in this component's lineage."""
        for klass in reversed(self.lineage):
            if klass.HOST is not None:
```

`endpoint/src/endpoint/components/base.py:248-250`:

```python
        """Return the nearest `AUTH` in the lineage, True where none is."""
        for klass in reversed(self.lineage):
            if klass.AUTH is not None:
```

`endpoint/src/endpoint/components/base.py:256-258`:

```python
        merged = dict(self.require_runtime().errors)
        for klass in self.lineage:
            merged.update(klass.error_map())
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.

### Fix

Add:
```python
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from library import serve  # tests/library.py

class Missing(NotFoundError): ...
class Gone(NotFoundError): ...

class Inner(Resource):
  HOST   = "https://inner.test"
  AUTH   = True
  ERRORS = {404: Gone}

  @operation.get("/")
  def get(self) -> dict: ...


class Outer(Namespace):
  HOST   = "https://outer.test"
  AUTH   = False
  ERRORS = {404: Missing}

  @resource(path="/in")
  def inner(self) -> Inner: ...


def test_the_nearest_declaration_wins():
  api = serve(Outer, status=404, auth=BearerAuth("secret"))
  try:
      api.c.inner.get()
  except NotFoundError as exc:
      assert type(exc) is Gone
  else:
      raise AssertionError("no error")
  assert api.transport.last.url == "https://inner.test/in"
  assert "Authorization" in api.transport.last.headers
```

**Trade-offs and behavior changes:**

None. A test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 22, 23 and 26 pass the full `tests` folder and fail the test

## components.base-06: Nothing tests that a component inherits its base class's `ERRORS`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/components/base.py:269-272`. `error_map`, lines 269-272
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says a subclass override wins over the inherited map. Reversing that order, or ignoring inherited maps, passes the suite.

### Evidence

Mutation rows 27 and 28.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 27 | 269 | base class's `ERRORS` wins over subclass | `tests` | survived | base-06 |
| 28 | 269 | `error_map` ignores inherited `ERRORS` | `tests` | survived | base-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/components/base.py:268-273`:

```python
        merged: dict[int, ErrorRule] = {}
        for klass in reversed(cls.__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged
```

### Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.

### Fix

Add:
```python
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from library import serve  # tests/library.py

class Missing(NotFoundError): ...
class Gone(NotFoundError): ...

def test_an_error_map_adds_to_the_one_it_inherits():
  class Base(Namespace):
      ERRORS = {404: Missing, 403: ForbiddenError}

  class Child(Base):
      ERRORS = {404: Gone}

  assert Child.error_map() == {404: Gone, 403: ForbiddenError}
```

**Trade-offs and behavior changes:**

None. A test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 27 and 28 pass the full `tests` folder and fail the test

## Considered

- auth.none-E1 (rejected) (`AUTH = NoAuth()` counts as true): not a finding. `AUTH` is `ClassVar[bool | None]`, so a type checker rejects it, and auth.none-01 fixes the text that invited it. operations.base settled `auth=` the same way.
- `bind` calls `declared_params()` each time, walking every mount beneath. Measured on the example clients: up to 122 us (`AsyncServers`), 97 us (GitHub `Repositories`). Small beside a network request.
- `COMPONENT_NAMES` leaves out `request`, which lives on the two mode classes. So an operation or resource may be named `request` and hides the escape hatch. Nothing in Endpoint calls it on a component, and a type checker reports the override.
- A component held after its client closed skips the "is closed" check. The real transports still raise `ConfigurationError`; its wording is transports.httpx_messages-04.
- `error_map` says "this class declares itself". It means without the client's map and the mount lineage; the next line says it walks the MRO.
- `bind` uses `copy`, so a subclass's mutable attributes are shared with the copy. I-012 chose this.

Every mutation tried is in `../original/modules/components.base.md`.

## Minor

- none

## Unproven

- none
