# components.base
Verdict: minor changes
Verified: 2026-12-23, 6 confirmed, 0 revised, 0 rejected

## components.base-01: A component's `ERRORS` is not checked
- Verdict:   confirmed -- reproduced; the move and the hook pass the suite, ruff, mypy and pyright, with errors.rules-01/-02, and make no import cycle
- Final severity: low
- Correction: Only for combining: operations.base-02 imports `check_errors` from `endpoint.errors` and drops its export from `endpoint.clients`.
- Decision: May `check_errors` become a public name of `endpoint.errors`? The layers allow no shared private home for it above `errors`.
- Where:     `BaseComponent.ERRORS`, line 66; `error_map`, line 262
- Type:      bug
- Severity:  low
- Problem:   From errors.rules-E1, the `ERRORS` half (operations.base-02 has `errors=`). A client's map is checked (I-015); a component's is not. A text key never matches, so the SDK's own exception is silently not raised. A value that is not callable raises a bare `TypeError` at the first matching response. Low: mypy rejects both, and no example does it.
- Evidence:  Probe on the unchanged source, for a `Namespace` with the map, against a 404:
  ```
  ERRORS={'404': Missing} op      !! NotFoundError GET https://api.test/t/1 returned 404
  ERRORS={'404': Missing} request !! NotFoundError GET https://api.test/t/1 returned 404
  ERRORS={404: 'Missing'} op      !! TypeError 'str' object is not callable
  ```
- Fix:       `clients` and `components` share a layer, so `components` may not import from `clients` (`tests/test_layers.py`). Move `check_errors` unchanged from `clients/checks.py` to `errors/rules.py`, export it from `endpoint.errors`, and import it from there in `clients/base.py`. Drop it, and the then unused `TYPE_CHECKING` block, from `clients/checks.py`. In `BaseComponent`:
  ```python
  def __init_subclass__(cls, **kwargs: object) -> None:
      """Refuse a class setting that could never work."""
      super().__init_subclass__(**kwargs)
      check_errors(cls.error_map())
  ```
  `error_map()` covers a map from a mixin too.
- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass (layer and public interface tests included). A bad map now raises `ConfigurationError` when the class is defined, so an SDK with a dead entry stops importing. `HTTPStatus` keys, function rules and `ERRORS = None` are still accepted. `endpoint`'s top-level names do not change; `endpoint.errors` gains `check_errors`. operations.base-02 should then import it from `endpoint.errors` instead of exporting it from `clients`.
- Test:
  ```python
  with pytest.raises(ConfigurationError, match="integer"):
      type("T", (Namespace,), {"ERRORS": {"404": NotFoundError}})
  with pytest.raises(ConfigurationError, match="neither"):
      type("T", (Namespace,), {"ERRORS": {404: "Missing"}})
  ```
  Fails before the fix, passes after.

## components.base-02: A component's `HOST` is not checked
- Verdict:   confirmed -- reproduced; fix and test pass on 3.12 and 3.14, alone and with components.base-01; `"https://"` and `"https://[::1"` stay accepted
- Final severity: low
- Where:     `BaseComponent.HOST`, line 68; `_direct_call`, line 232
- Type:      bug
- Severity:  low
- Problem:   A client's host is checked (`check_host`); a component's is not. With a query, the path is appended inside the query and the request goes out, with the credential. With `""`, a declared call uses the client's host with the credential, but `request` on the same component silently drops it. Without a scheme, nothing fails until a call. Low: a wrong `HOST` is rare and no example has one.
- Evidence:  `Namespace` with `PATH = "/t"`, client with `BearerAuth`, `MockTransport`. `op` is a declared `get`, `request` is `component.request("GET", "/1", dict)`:
  ```
  HOST='https://uploads.test?k=1'  sent: [('https://uploads.test?k=1/t/1', ['Authorization']), (same)]
  HOST=''                          sent: [('https://api.test/t/1', ['Authorization']), ('https://api.test/t/1', [])]
  HOST='uploads.test'  ConfigurationError 'uploads.test/t/1' does not start with http:// or https://  (at the call)
  ```
- Fix:       In the `__init_subclass__` of components.base-01 (import `hide_credentials` from `endpoint.messages`):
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
- Trade-off: Tested alone (with its own hook): 1603 passed, 1 skipped; ruff and mypy pass. `HOST` with `""`, a query, a fragment or no scheme now raises at class definition. An upper-case scheme and a path prefix are still accepted. A custom transport that accepted a host without a scheme would be refused. `"https://"` alone is still accepted, though a client refuses it.
- Test:
  ```python
  @pytest.mark.parametrize("host", ["", "files.test", "https://files.test?k=1"])
  def test_a_components_host_is_checked(host):
      with pytest.raises(ConfigurationError, match="HOST"):
          type("T", (Namespace,), {"HOST": host})
  ```
  Fails before the fix, passes after.

## components.base-03: `bind` gives an unnamed error for a refused value of a fixed name
- Verdict:   confirmed -- reproduced; applied with messages.segments-02 for the first time: no conflict, `bind` raises DefinitionError and `request` names the parameter
- Final severity: low
- Where:     `bind`, line 140
- Type:      contract
- Severity:  low
- Problem:   From messages.segments-E1. `bind(kind=None)`, `""` or `".."` on a name the mount fixed raises `RequestValidationError` from `same_segment`. It does not name the parameter. The docstring says `DefinitionError`.
- Evidence:  Mount `namespace(kind="x")` on `PATH = "/t/{kind}"`:
  ```
  bind(kind='y')  !! DefinitionError F.kind is fixed to 'x' by its mount and cannot be bound to 'y'
  bind(kind=None) !! RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
  bind(kind='')   !! RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
  ```
- Fix:       Import `RequestValidationError` from `endpoint.errors`, then:
  ```python
  for name in self.fixed & set(params):
      try:
          same = same_segment(params[name], self.bound[name])
      except RequestValidationError:
          same = False
      if not same:
          raise DefinitionError(...)  # unchanged
  ```
- Trade-off: Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only fixed names with a value that has no path text change, from `RequestValidationError` to `DefinitionError`. Code catching the former around `bind` would miss it. `request` is not changed (messages.segments-02).
- Test:
  ```python
  # api mounts PATH = "/{kind}" with namespace(kind="x")
  for value in (None, "", ".."):
      with pytest.raises(DefinitionError, match="kind is fixed"):
          api.items.bind(kind=value)
  ```
  Fails before the fix, passes after.

## components.base-04: Nothing tests that `request` on a component with its own `HOST` sends credentials
- Verdict:   confirmed -- mutation 17 passes the full `tests` folder and fails the test
- Final severity: low
- Where:     `_direct_call`, line 232
- Type:      test
- Severity:  low
- Problem:   Without the scoped runtime, the component's host counts as another origin, so `request` sends no credential. `HOST` promises the opposite. The suite passes.
- Evidence:  Mutation row 17.
- Fix:       Add to `tests`. These tests are in one new file. On the unchanged source they pass on 3.12 and 3.14, and ruff passes. Each mutation below was run against them and fails.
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
- Trade-off: None. A test only; checked it passes with no source change.
- Test:      The test above.

## components.base-05: Nothing tests that the nearest `HOST`, `AUTH` and `ERRORS` win
- Verdict:   confirmed -- mutations 22, 23 and 26 pass the full `tests` folder and fail the test
- Final severity: low
- Where:     `declared_host` line 242, `sends_auth` line 249, `merged_errors` line 257
- Type:      test
- Severity:  low
- Problem:   `docs/guides/components.md` says "The nearest declaration wins". Making the outermost win in any of the three passes the suite. A nested component would then send to the wrong host, drop or add credentials, or raise its parent's exception.
- Evidence:  Mutation rows 22, 23 and 26.
- Fix:       Add:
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
- Trade-off: None. A test only; checked it passes with no source change.
- Test:      The test above.

## components.base-06: Nothing tests that a component inherits its base class's `ERRORS`
- Verdict:   confirmed -- mutations 27 and 28 pass the full `tests` folder and fail the test
- Final severity: low
- Where:     `error_map`, lines 269-272
- Type:      test
- Severity:  low
- Problem:   The docstring says a subclass override wins over the inherited map. Reversing that order, or ignoring inherited maps, passes the suite.
- Evidence:  Mutation rows 27 and 28.
- Fix:       Add:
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
- Trade-off: None. A test only; checked it passes with no source change.
- Test:      The test above.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Python 3.14, whole `tests` folder, `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 89 | `path_template` returns `/` | `tests` | caught |  |
| 2 | 97 | `declared_params` ignores `seen` | `tests` | caught |  |
| 3 | 103 | `unbound` ignores bound values | `tests` | caught |  |
| 4 | 112 | `is_ready` inverted | `tests` | caught |  |
| 5 | 129 | `bind` accepts mount-path names only | `tests` | caught |  |
| 6 | 129 | `bind` accepts names declared beneath only | `tests` | caught |  |
| 7 | 131 | no refusal of an unknown name | `tests` | caught |  |
| 8 | 140 | no refusal of a fixed name | `tests` | caught |  |
| 9 | 148 | `bind` drops earlier values | `tests` | caught |  |
| 10 | 147 | `bind` mutates the receiver | `tests` | caught |  |
| 11 | 174 | `attach` forgets the lineage | `tests` | caught |  |
| 12 | 174 | `attach` forgets `fixed` | `tests` | caught |  |
| 13 | 187 | `require_runtime` never refuses | `tests` | caught |  |
| 14 | 208 | `url_for` skips `check_fixed` | `tests` | caught |  |
| 15 | 211 | `url_for` joins the host to a complete URL | `tests` | caught |  |
| 16 | 213 | `url_for` ignores `HOST` | `tests` | caught |  |
| 17 | 232 | `_direct_call` does not scope the runtime to `HOST` | `tests` | survived | base-04 |
| 18 | 236 | `request` always signs | `tests` | caught |  |
| 19 | 236 | `request` gives the call no error map | `tests` | caught |  |
| 20 | 230 | `request` ignores `path_params` | `tests` | caught |  |
| 21 | 244 | `HOST` keeps its trailing slash | `tests` | caught |  |
| 22 | 242 | outermost `HOST` wins | `tests` | survived | base-05 |
| 23 | 249 | outermost `AUTH` wins | `tests` | survived | base-05 |
| 24 | 251 | default of `sends_auth` is `False` | `tests` | caught |  |
| 25 | 256 | client error map dropped | `tests` | caught |  |
| 26 | 257 | outermost component's `ERRORS` wins | `tests` | survived | base-05 |
| 27 | 269 | base class's `ERRORS` wins over subclass | `tests` | survived | base-06 |
| 28 | 269 | `error_map` ignores inherited `ERRORS` | `tests` | survived | base-06 |
| 29 | 276 | `repr` always says ready | `tests` | survived | No finding. Debugging text only; no caller reads it |
| 30 | 281 | `COMPONENT_NAMES` leaves out instance attributes | `tests` | caught |  |
| 31 | 80 | `__init__` ignores `bound=` | `tests` | survived | No finding. A mount sets `bound` through `attach`; the docstring says an SDK never constructs a component |
| 32 | 82 | `__init__` ignores `lineage=` | `tests` | caught |  |

## Considered and kept
- auth.none-E1 (`AUTH = NoAuth()` counts as true): not a finding. `AUTH` is `ClassVar[bool | None]`, so a type checker rejects it, and auth.none-01 fixes the text that invited it. operations.base settled `auth=` the same way.
- `bind` calls `declared_params()` each time, walking every mount beneath. Measured on the example clients: up to 122 us (`AsyncServers`), 97 us (GitHub `Repositories`). Small beside a network request.
- `COMPONENT_NAMES` leaves out `request`, which lives on the two mode classes. So an operation or resource may be named `request` and hides the escape hatch. Nothing in Endpoint calls it on a component, and a type checker reports the override.
- A component held after its client closed skips the "is closed" check. The real transports still raise `ConfigurationError`; its wording is transports.httpx_messages-04.
- `error_map` says "this class declares itself". It means without the client's map and the mount lineage; the next line says it walks the MRO.
- `bind` uses `copy`, so a subclass's mutable attributes are shared with the copy. I-012 chose this.

## Unproven
None.
