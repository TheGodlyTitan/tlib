# clients.base
Verdict: minor changes
Verified: 2026-12-23, 5 confirmed, 2 revised, 0 rejected

## clients.base-01: A `CODECS` key with a parameter never matches, and case can undo an override
- Verdict:   confirmed -- parameter key and case order reproduced; the fix alone passes and both tests catch it
- Final severity: low
- Where:     `BaseClient.__init__`, lines 157-160
- Type:      bug
- Severity:  low
- Problem:   From codecs.registry-E1. Keys are lowercased but keep their parameters, while every lookup passes a bare media type. So `"application/atom+xml; charset=utf-8"` is never used and the built-in `+xml` codec reads the body. Also, classes are merged before keys are lowercased. With `text/x`, then `Text/X`, then `text/x` down three classes, the middle class wins.
- Evidence:  `merge_declared` as `__init__` uses it, then lowercased:
  ```python
  class K1(Client): CODECS = {"text/x": "k1"}
  class K2(K1):     CODECS = {"Text/X": "k2"}
  class K3(K2):     CODECS = {"text/x": "k3"}
  print({m.lower(): c for m, c in merge_declared(K3, "CODECS").items()})   # {'text/x': 'k2'}
  ```
  codecs.registry-E1 shows the parameter key is not used.
- Fix:       Import `bare_media` from `endpoint.messages`, then:
  ```python
  codecs = {
      bare_media(media): codec
      for mapping in inherited_maps(kind, "CODECS")
      for media, codec in mapping.items()
  }
  ```
- Trade-off: A key with parameters is now used, so such a client may decode or encode with a different codec. Two keys that differ only in parameters collapse, the last one wins. A non-text key still raises `AttributeError`, as today. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:
  ```python
  def test_a_codec_key_is_matched_without_its_parameters(mode):
      library = mode.library(mode.mock(), CODECS={"Text/X; charset=utf-8": XMLCodec()})
      assert "text/x" in library.runtime.codecs

  def test_a_subclass_codec_wins_in_any_case():
      a, b, c = CSVCodec(), CSVCodec(), CSVCodec()
      class One(Client):
          HOST, CODECS = "https://a.test", {"text/x": a}
      class Two(One):
          CODECS = {"Text/X": b}
      class Three(Two):
          CODECS = {"text/x": c}
      assert Three(transport=BLOCKING.mock()).runtime.codecs["text/x"] is c
  ```

## clients.base-02: A namespace named `request` or `follow` hides the client's method
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; an incomplete part of I-010; the fix alone passes
- Final severity: low
- Where:     `CLIENT_NAMES`, lines 310-313
- Type:      bug
- Severity:  low
- Problem:   The set is built from `dir(BaseClient)`. `request` and `follow` live on `Client` and `AsyncClient`, so they are missing. A namespace with either name is accepted and the client loses that method. `close` is in the same position and is added by hand. I-010 is incomplete here.
- Evidence:
  ```python
  class Follows(Namespace[dict]):
      PATH = "/follow"
  class Api(Client):
      HOST = "https://a.test"
      @namespace()
      def follow(self) -> Follows: ...
  Api(transport=MockTransport([Route.json("GET", "/x", {})])).follow("/x", dict)
  # TypeError: 'Follows' object is not callable
  ```
- Fix:
  ```python
  "transport", "runtime", "closed", "bound", "close", "host", "request", "follow",
  ```
- Trade-off: An SDK with a namespace of either name now raises `DefinitionError`, even if it never called the method. It must rename the attribute (the path is unchanged). None in `examples`. Tested alone: `tests` 1605 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:      Also covers mutation 24, since the existing test takes its names from `CLIENT_NAMES` itself.
  ```python
  @pytest.mark.parametrize("name", ["request", "follow", "close"])
  def test_a_namespace_may_not_hide_an_undeclared_call(name):
      def stub(self) -> Things: ...          # any Namespace
      for base in (Client, AsyncClient):
          with pytest.raises(DefinitionError, match="Endpoint uses itself"):
              type("Api", (base,), {name: namespace()(stub)})
  ```

## clients.base-03: `host=""` silently uses the class's `HOST`
- Verdict:   confirmed -- reproduced; the fix alone passes
- Final severity: low
- Where:     `BaseClient.__init__`, line 130
- Type:      bug
- Severity:  low
- Problem:   `host or type(self).HOST` treats an empty string as not given. `host=os.environ.get("API_URL", "")` with the variable unset sends requests, with credentials, to the class's host (often production). `adapter` and `transport` use `is not None`.
- Evidence:
  ```python
  class P(Client): HOST = "https://prod.test"
  P(host="", transport=MockTransport()).host      # 'https://prod.test'
  ```
- Fix:
  ```python
  resolved = host if host is not None else type(self).HOST
  ```
- Trade-off: A caller who passes `""` to mean "use the default" now gets `ConfigurationError` ("has no host"). No example does. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:
  ```python
  def test_an_empty_host_is_not_replaced_by_the_class_host(mode):
      with pytest.raises(ConfigurationError, match="no host"):
          mode.library(mode.mock(), {"host": ""})
  ```

## clients.base-04: Client `params=` and `QUERY_PARAMS` reach the URL as their Python `repr`
- Verdict:   revised -- outputs rerun; the fix as written raises `RequestValidationError` from the constructor, after the default transport is made, and repeats a line `direct_call` and engine.requests-01 also need
- Final severity: low
- Correction: One helper covers the three. In `messages/query.py`, exported from `endpoint.messages`:
  ```python
  def encode_params(params: Mapping[str, object]) -> list[tuple[str, str]]:
      """Return a mapping of query parameters as pairs, `None` left out."""
      return [
          pair for name, value in params.items() if value is not None
          for pair in encode_query(name, value, QueryStyle.REPEAT)
      ]
  ```
  `direct_call` uses it for `params` and engine.requests-01 for `options.params`. In `BaseClient.__init__`, before the transport is made:
  ```python
  try:
      query_params = tuple(encode_params(defaults))
  except RequestValidationError as exc:
      raise ConfigurationError(f"params= or QUERY_PARAMS: {exc}") from exc
  ```
  Order: messages.query-01 first (else a flag default splits into bits), then engine.requests-02 (enum names), then this and engine.requests-01. A default that renders as `a[b]` is no longer removed by `options.params={"a": None}`.
- Where:     `BaseClient.__init__`, lines 152 and 175
- Type:      bug
- Severity:  low
- Problem:   Every other query value goes through `encode_query`. Client defaults do not, so `None` is sent as `None`, `True` as `True`, a list as `[1, 2]`. I-005 did not reach this path. engine.requests-01 covers only `options.params`. The type is `Mapping[str, str]`, so only untyped or unchecked values meet it.
- Evidence:  `Client("https://a.test", params=p).request("GET", "/x", dict)` through `HTTPXTransport` over `httpx2.MockTransport`:
  ```
  {'a': True}    -> ?a=True
  {'a': None}    -> ?a=None
  {'a': [1, 2]}  -> ?a=%5B1%2C%202%5D
  {'a': E.A}     -> ?a=E.A
  ```
- Fix:       Import `encode_query` and `QueryStyle` from `endpoint.messages`, then:
  ```python
  query_params = tuple(
      pair for name, value in defaults.items() if value is not None
      for pair in encode_query(name, value, QueryStyle.REPEAT)
  ),
  ```
- Trade-off: Text and numbers are unchanged. `None` and empty collections are omitted (so `params={"format": None}` now drops a class default). `True` becomes `true`, an enum its value, a list repeats the name, a mapping becomes `a[b]`. `bytes` and objects with no text form raise `RequestValidationError` when the client is made (today `b'x'` sends `x`). Runs once per client. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:
  ```python
  def test_a_client_default_is_written_like_any_query_value(mode):
      transport = mode.mock(Route.json("GET", "/x", {}))
      library   = mode.library(transport, {"params": {"on": True, "off": None}})
      mode.run(lambda: library.request("GET", "/x", dict))
      assert transport.last.query == (("on", "true"),)
  ```

## clients.base-05: `ADAPTER` set to an instance raises a bare `TypeError`
- Verdict:   revised -- reproduced; testing for a class refuses a factory that works today
- Final severity: low
- Correction: Test `if not callable(declared):` instead of `isinstance(declared, type)`, with the same message. It refuses the instance and keeps a `functools.partial` factory.
- Where:     `default_adapter`, lines 201-203
- Type:      bug
- Severity:  low
- Problem:   `adapter=StdlibAdapter` (a class) is refused with a clear message. The opposite slip, `ADAPTER = StdlibAdapter()`, is not. A type checker flags it.
- Evidence:  `TypeError: 'StdlibAdapter' object is not callable` when the client is made.
- Fix:
  ```python
  if declared is not None:
      if not isinstance(declared, type):
          raise ConfigurationError(
              f"{type(self).__name__}.ADAPTER takes a class, such as "
              f"StdlibAdapter; pass an instance as adapter=",
          )
      return declared()
  ```
- Trade-off: A callable non-class, such as a `functools.partial` factory, is now refused. The type is `type[ResponseAdapter]` and no example uses one. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:
  ```python
  def test_an_adapter_class_attribute_must_be_a_class(mode):
      with pytest.raises(ConfigurationError, match="takes a class"):
          mode.library(mode.mock(), ADAPTER=StdlibAdapter())
  ```

## clients.base-06: Nothing tests that a client's own settings win over the defaults
- Verdict:   confirmed -- mutations 10 and 13; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `BaseClient.__init__`, lines 152 and 184
- Type:      test
- Severity:  low
- Problem:   Letting `QUERY_PARAMS` beat `params=`, or the built-in codecs beat the client's `CODECS`, passes the suite. The second would silently ignore an SDK's XML codec.
- Evidence:  Mutations 10 and 13.
- Fix:       Add:
  ```python
  def test_a_clients_own_settings_win_over_the_defaults(mode):
      own       = XMLCodec(lists=("entry",))
      transport = mode.mock(Route.json("GET", "/x", {}))
      library   = mode.library(
          transport, {"params": {"v": "2"}},
          QUERY_PARAMS = {"v": "1"},
          CODECS       = {"application/xml": own},
      )
      assert library.runtime.codecs["application/xml"] is own
      mode.run(lambda: library.request("GET", "/x", dict))
      assert transport.last.query == (("v", "2"),)
  ```
- Trade-off: None. A test only; passes on the unchanged source.
- Test:      The test above; it fails on both mutations.

## clients.base-07: Nothing tests `bound=` on the client's own URLs
- Verdict:   confirmed -- mutations 14 and 21; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `__init__` line 165; `url_for` line 283
- Type:      test
- Severity:  low
- Problem:   `url_for` can ignore `bound`, and the client can keep the caller's dict instead of a copy, with the suite passing.
- Evidence:  Mutations 14 and 21.
- Fix:       Add:
  ```python
  def test_a_bound_value_is_kept_and_fills_the_clients_own_url():
      bound   = {"book_id": 1}
      library = BLOCKING.library(BLOCKING.mock(), {"bound": bound})
      bound["book_id"] = 2
      assert library.url_for("/books/{book_id}", {}) == f"{HOST}/books/1"
  ```
- Trade-off: None. A test only; passes on the unchanged source.
- Test:      The test above; it fails on both mutations.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 59 | syntax error (setup check) | tests | caught | |
| 2 | 130 | `HOST` wins over `host=` | tests | caught | |
| 3 | 131 | no-host check removed | tests | caught | |
| 4 | 141 | `check_errors` skipped | tests | caught | |
| 5 | 142 | `check_auth` skipped | tests | caught | |
| 6 | 143 | `check_adapter` skipped | tests | caught | |
| 7 | 144 | timeout check skipped | tests | caught | |
| 8 | 145 | deadline check skipped | tests | caught | |
| 9 | 146 | `check_bound` skipped | tests | caught | |
| 10 | 152 | `QUERY_PARAMS` wins over `params=` | tests | survived | clients.base-06 |
| 11 | 174 | class headers win over `headers=` | tests | caught | |
| 12 | 158 | codec keys not lowercased | tests | caught | |
| 13 | 184 | default codecs win over own | tests | survived | clients.base-06 |
| 14 | 165 | `bound` not copied | tests | survived | clients.base-07 |
| 15 | 167 | async lock not made | tests | caught (suite hangs) | |
| 16 | 185 | `MAX_REDIRECTS` ignored | tests | caught | |
| 17 | 202 | `ADAPTER` ignored | tests | caught | |
| 18 | 347 | inherited maps child first | tests | caught | |
| 19 | 348 | `getattr` in place of `vars` | tests | survived | Same result under single inheritance; not worth a test |
| 20 | 265 | closed client still usable | tests | caught | |
| 21 | 282 | client `url_for` ignores `bound` | tests | survived | clients.base-07 |
| 22 | 301 | direct call unsigned | tests | caught | |
| 23 | 306 | `repr` shows the password | tests | caught | |
| 24 | 312 | `close` not reserved | tests | survived | clients.base-02 (its test) |
| 25 | 312 | other kept names dropped | tests | caught | |
| 26 | 333 | unknown `bound` names allowed | tests | caught | |

## Considered and kept
- A class passed as `transport=` is transports.checks-01. It cannot share a helper with clients.checks-02: `transports` sits below `clients`.
- `check_transport` runs after the default transport is made, so a later failure leaves it unclosed. Nothing has connected yet, so nothing leaks.
- `MAX_REDIRECTS`, `IDEMPOTENCY_HEADER` and `ERROR_BASE` are not checked. They are typed class attributes that an SDK author writes once; wrong values need an ignored type error.
- A non-text header value is refused at the call with `RequestValidationError` naming the header. The message is clear.
- `BaseClient` used directly raises `NotImplementedError`. It is a base class.
- `merge_declared` and `check_bound` are functions, not methods, so namespaces keep the names. The comment says so.

## Unproven
- `asyncio.Lock` binds to the first event loop that contends for it. An `AsyncClient` reused across `asyncio.run` calls might then fail on renewal. The real transport's pool would also break across loops, so this needs a decision on whether that use is supported.
