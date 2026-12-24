# clients.checks
Verdict: needs work
Verified: 2026-12-23, 1 confirmed, 3 revised, 0 rejected

## clients.checks-01: A coroutine function is accepted where nothing will await it
- Verdict:   revised -- reproduced for both clients; `Scrydex`'s async client takes `on_request=budget.check`, so medium holds; the fix misses async `__call__`, names the wrong type for a class, and its test edit drops the only cover of the runtime check
- Final severity: medium
- Correction: Three changes to the fix.
  (1) In `check_observer` also refuse `iscoroutinefunction(type(observer).__call__)`, which catches an object with `async def __call__`.
  (2) In `check_auth`, test `iscoroutinefunction(apply)` after the class/`callable` test, not before: `auth=AsyncApply` (the class) otherwise reports "type.apply()".
  (3) The existing test must change, but not as proposed: once the client is refused at construction, nothing reaches the check in `engine/renewal.py`. Give that test a plain `refresh` that returns a coroutine, and add the construction test separately:
  ```python
  class Returning(AsyncToken):
      def refresh(self, response):
          return super().refresh(response)
  ```
  Checked: `functools.partial` of an async function and `AsyncMock` are refused; `MagicMock`, `print`, a `partial` of `print` and a bound method pass. A sync decorator around an async function is still missed. No legitimate callable is refused: neither client ever awaits an observer or `apply`, and the async client keeps an async `refresh`. With this: 1628 passed, 1 skipped; ruff and mypy clean.
- Decision: Refusing an async `refresh` when a blocking client is made breaks one that never meets a 401. Accept that?
- Where:     `check_auth`, lines 72-88; no check for `on_request`, `on_response` or `refresh` (`clients/base.py`)
- Type:      bug
- Severity:  medium
- Problem:   From auth.base-E1 and auth.renewable-E1. An `async def on_request` is never run, so a spending cap that refuses by raising lets every request through, with only a `RuntimeWarning`. `docs/observers.md` shows that cap for `Scrydex`, which is an `AsyncClient`. An `async def apply` fails at the first call with a raw `AttributeError`. A blocking client with an async `refresh` fails only at the first 401. A type checker flags the observers (mypy `arg-type`), untyped users get no error.
- Evidence:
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
  The blocking `Client` does the same. auth.base-E1 and auth.renewable-E1 show the other two.
- Fix:       In `checks.py`, `from inspect import iscoroutinefunction`, export `check_observer`, and add:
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
- Trade-off: These now raise when the client is made. An async observer that only logged did nothing before, but its client worked. An async `refresh` on a blocking client worked until a 401, so a client that never met one now fails. `test_a_blocking_client_refuses_an_awaited_renewal` must build the client inside `pytest.raises`; with that edit `tests` gave 1603 passed, 1 skipped (without it, that one test fails). `examples` 433 passed; ruff and mypy clean. An object with `async def __call__` is still not detected. The check in `engine/renewal.py` stays for a plain function that returns a coroutine. Runs once per client. No signature change. Independent of components.base-01, which removes `check_errors` and the `TYPE_CHECKING` block from this file.
- Test:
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

## clients.checks-02: `cache=`, `retry=` and `CODECS` values are not checked
- Verdict:   revised -- reproduced for all five; as written it also refuses `CODECS = {"text/csv": None}`, which works today and switches a built-in codec off
- Final severity: low
- Correction: Check only codecs that are set:
  ```python
  for media, codec in merge_declared(type(self), "CODECS").items():
      if codec is not None:  # None switches a built-in codec off.
          check_object(f"CODECS[{media!r}]", codec, ("decode", "encode"))
  ```
  Keep the order of the fix and its `client.py` edit: `check_cache` must run first, or `test_a_blocking_client_refuses_an_awaited_cache` fails (tried). `retry=False` and `cache=False` are no working inputs lost. A codec with only `decode` is refused, as the trade-off says.
- Where:     no check; `clients/base.py` lines 157-177, `Client.check_cache`
- Type:      bug
- Severity:  low
- Problem:   From codecs.base-E2 and cache.cache-E1; `retry=` is the same gap. A class in place of an instance, or a wrong object, is accepted or fails with a raw error. `cache=MemoryCache` silently never caches. `adapter=` and `auth=` given as classes are refused at once.
- Evidence:  Each on a `Client`, then one `GET`:
  ```
  cache=MemoryCache            -> works, logs "the cache could not be read: TypeError", caches nothing
  cache=object()               -> AttributeError 'object' object has no attribute 'get'
  retry=3                      -> AttributeError 'int' object has no attribute 'budget'
  retry=RetryPolicy            -> AttributeError 'member_descriptor' object has no attribute 'earn'
  CODECS={"text/csv": CSVCodec} -> accepted (codecs.base-E2 shows the raw error on use)
  ```
- Fix:       One helper in `checks.py`, exported:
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
- Trade-off: These now raise when the client is made. A cache with only `get` and `set` is still accepted, as the engine calls no other method. A codec with only one of `decode` and `encode` is now refused, though the `Codec` protocol asks for both. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean. Runs once per client.
- Test:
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

## clients.checks-03: `check_host` accepts a bad port and stray spaces
- Verdict:   revised -- hosts reproduced; the new refusal of `https://u:SEC/RET@a.test` prints the password, since `hide_credentials` does not hide it
- Final severity: low
- Correction: Apply messages.origins-01 (with its corrected pattern) first or together. The fix itself is right: the error is raised outside the `except`, so the `ValueError` naming the port is not chained.
- Owner: messages.origins-01 (hiding the password)
- Where:     `check_host`, lines 26-49
- Type:      bug
- Severity:  low
- Problem:   A host read from a file or environment variable with a trailing newline or space is accepted. I-015 promises to refuse a setting that could never work. The newline and a bad port fail at each call (and a retry policy may repeat a transport failure); a space is sent as `%20` inside the host name.
- Evidence:  Through `HTTPXTransport` over `httpx2.MockTransport`:
  ```
  'https://a.test\n'    -> accepted; call: RequestValidationError Invalid non-printable ASCII character
  'https://a.test '     -> accepted; wire https://a.test%20/x
  'https://a.test:abc'  -> accepted; call: RequestValidationError Invalid port: 'abc'
  'https://a.test:99999'-> accepted; wire https://a.test:99999/x
  ```
- Fix:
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
- Trade-off: These hosts now raise. A custom transport that accepted one would be refused. A space inside a path prefix is still accepted and encoded. A leading space was already refused. Tested alone: `tests` 1603 passed, 1 skipped; `examples` 433 passed; ruff and mypy clean.
- Test:
  ```python
  @pytest.mark.parametrize("host", [
      "https://a.test:abc", "https://a.test:99999", "https://a .test",
      "https://a.test ", "https://a.test\n", "https://a.test/v1 ",
  ])
  def test_a_host_that_cannot_be_reached_is_refused(mode, host):
      with pytest.raises(ConfigurationError, match="not a URL"):
          mode.library(mode.mock(), {"host": host})
  ```

## clients.checks-04: Three promises of the checks are untested
- Verdict:   confirmed -- mutations 27, 32, 38 and 39; mutation rerun: the full `tests` folder misses it, the proposed test catches it and passes on the unchanged source
- Final severity: low
- Where:     `check_host` lines 35 and 49; `check_adapter` line 104
- Type:      test
- Severity:  low
- Problem:   The suite passes if the trailing slash is kept, if a refused host's password appears in the error, or if only one of `decode` and `encode` is required.
- Evidence:  Mutations 27, 32, 38 and 39.
- Fix:       Add:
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
- Trade-off: None. Tests only; they pass on the unchanged source.
- Test:      The tests above; they fail on all four mutations.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 27 | 49 | trailing slash kept | tests | survived | clients.checks-04 |
| 28 | 44 | query allowed | tests | caught | |
| 29 | 44 | fragment allowed | tests | caught | |
| 30 | 40 | no host name needed | tests | caught | |
| 31 | 40 | no scheme needed | tests | caught | |
| 32 | 35 | error shows the password | tests | survived | clients.checks-04 |
| 33 | 61 | status type unchecked | tests | caught | |
| 34 | 65 | rule unchecked | tests | caught | |
| 35 | 82 | `auth` class allowed | tests | caught | |
| 36 | 87 | message shows the `auth` value | tests | caught | |
| 37 | 99 | adapter class allowed | tests | caught | |
| 38 | 104 | `encode` not required | tests | survived | clients.checks-04 |
| 39 | 104 | `decode` not required | tests | survived | clients.checks-04 |
| 40 | 122 | zero seconds allowed | tests | caught | |

Numbers run across the group; see the other `clients` reports.

## Considered and kept
- auth.base-E1, the "returns nothing" half: an `apply` that forgets `return` cannot be seen when the client is made. A type checker rejects it.
- components.base-01 moves `check_errors` to `errors/rules.py`. The move is right: it needs only `errors`, and `components` may not import `clients`. Rows 33 and 34 then belong with the moved function.
- `check_seconds` takes `True` and `math.inf`. `inf` is documented as "no limit"; `True` is not a plausible slip.
- `check_auth` does not show the value, since it may be the token.
- `check_adapter` keeps its own message ("is not an adapter") rather than using `check_object` from clients.checks-02, which would lose the `ADAPTER` hint.

## Unproven
None.
