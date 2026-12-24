# transports.httpx_messages
Verdict: needs work
Verified: 2026-12-23, 4 confirmed, 2 revised, 0 rejected

## transports.httpx_messages-01: A client's own `params` replace the whole query of every request
- Verdict:   revised -- reproduced on httpx2 2.0.0 and 2.18.1, lent and own client, whole, streamed, awaited and followed links; but the fix breaks a lent client's `base_url`, and the severity is one step too high
- Final severity: medium
- Correction: Severity: the result is wrong data with no error, but it needs client `params`. No example, test or page sets them (Endpoint has its own `params=` and `QUERY_PARAMS`), though `docs/guides/clients.md` says to set "any other option on the session itself". That is a plausible case, not ordinary use. Fix it first among the mediums.
  Documentation: HTTPX2's "Merging of configuration" (docs/advanced/clients.md) says query parameters of client and request "are combined together". It says nothing about a query already in the URL. Plain httpx2 drops that one too, so the fault is in how Endpoint hands the query over.
  Fix: `built.url = httpx2.URL(complete_url(...))` replaces the whole URL. For a transport used directly with a relative URL and a session with `base_url`, `https://a.test/v1/x` becomes `/x`, which cannot be sent. Replace only the query:
  ```python
  def build_call(
      client:  httpx2.Client | httpx2.AsyncClient,
      request: Request,
  ) -> httpx2.Request:
      """Return the HTTPX request for `request`, the client's params added.

      HTTPX replaces a URL's own query where the client has params, and the
      call's parameters are in the URL.
      """
      import httpx2

      built = client.build_request(**send_kwargs(request))
      if client.params:
          named = httpx2.URL(complete_url(request)).params
          extra = [
              pair for pair in client.params.multi_items() if pair[0] not in named
          ]
          whole     = httpx2.URL(complete_url(request.with_params(extra)))
          built.url = built.url.copy_with(query=whole.query)
      return built
  ```
  The rest of the fix stands. Checked with it: the call's own query is byte for byte the one sent without client params (30,000 random queries, httpx2 2.0.0 and 2.18.1); `tests` and `examples` pass on 2.0.0 and 2.18.1. Per call: 77 -> 78 us without client params, 119 -> 173 us with them. A subclass of `httpx2.Client` that overrides `request` is no longer called for whole calls; streams already used `send`.
  Add to the test, awaited as well: a session with `base_url="https://a.test/v1"` and `params={"v": "2"}` sends `Request("GET", "/x", params=(("b", "1"),))` to `https://a.test/v1/x?b=1&v=2`.
- Where:     `send_kwargs`, lines 152-167, used by `send` and `stream` in `httpx.py` and `async_httpx.py`
- Type:      bug
- Severity:  high
- Problem:   Endpoint writes the query into the URL (`complete_url`). HTTPX replaces the URL's query when the client has `params`. So every parameter of the call, every query API key and the query of every followed link are dropped with no error. It meets anyone who lends a session with default `params` (`docs/guides/clients.md` says to set options on the session), or passes `params=` to `HTTPXTransport`.
- Evidence:  Real loopback server. Same output on httpx2 2.0.0 and 2.18.1, blocking, awaited and streamed.
  ```python
  with httpx2.Client(params={"api_version": "2"}) as session:
      with Client(host=url, auth=ApiKeyAuth("k", "key", "query"), transport=HTTPXTransport(session)) as api:
          print(api.request("GET", "/get", dict, params={"page": "3"})["args"])
  with Client(host=url, transport=HTTPXTransport(params={"api_version": "2"})) as api:
      print(api.request("GET", "/get", dict, params={"page": "3"})["args"])
  ```
  ```
  {'api_version': '2'}
  {'api_version': '2'}
  ```
  `page` and `key` are gone. The cause is `httpx2/_client.py` `_merge_queryparams` followed by `URL(url, params=...)`, which replaces the query.
- Fix:       Add to `httpx_messages.py` (and to `__all__`):
  ```python
  def build_call(client, request) -> httpx2.Request:
      """Return the HTTPX request for `request`, the client's params added."""
      import httpx2

      built = client.build_request(**send_kwargs(request))
      if client.params:
          named = httpx2.URL(complete_url(request)).params
          extra = [
              pair for pair in client.params.multi_items() if pair[0] not in named
          ]
          built.url = httpx2.URL(complete_url(request.with_params(extra)))
      return built
  ```
  In both transports, `send` calls `self.client.send(build_call(self.client, request), follow_redirects=False)` in place of `self.client.request(...)`, and `stream` uses `built = build_call(self.client, request)`.
- Trade-off: No public signature changes. With no client `params` the request is built as before. With them, the call's own parameters and the URL's query are now kept, and a client parameter of the same name gives way to the call's. Client parameters still go to every origin, as today. `client.request` is `build_request` plus `send`; a lent client's `auth` still applies (checked). `MockTransport` timing per call, 5,000 calls, best of 7: without client params 126 -> 113 us (noise); with them 195 -> 261 us, from parsing the URL a second time. Full `tests` and `examples`, ruff and mypy pass.
- Test:
  ```python
  def test_a_client_with_params_keeps_the_query(server):
      with httpx2.Client(params={"v": "2"}) as session:
          with BLOCKING.client(host=server.url, transport=HTTPXTransport(session)) as api:
              assert api.request("GET", "/get?a=1", dict, params={"b": "3"})["args"] == {"a": "1", "b": "3", "v": "2"}
              found = api.request("GET", "/get", BLOCKING.stream, params={"b": "3"}).read()
              assert found.json()["args"] == {"b": "3", "v": "2"}
  ```

## transports.httpx_messages-02: A wrong `Content-Length` header lets a raw `h11` error escape
- Verdict:   revised -- the raw `h11` error is real on httpx2 2.0.0 and 2.18.1, but the fix imports a package that is not always installed
- Final severity: low
- Correction: On Emscripten httpx2 2.18.1 does not install httpcore2, so h11 is missing too (its `Requires-Dist` markers). `import h11` in `translate_errors` would then fail every request there. This is read from the package metadata, not run. Know the error by its module, as the last clause:
  ```python
  except Exception as exc:
      # HTTPX lets h11's own through while it writes a body. Known by its
      # module, since httpx2 does not install h11 on every platform.
      if type(exc).__module__.partition(".")[0] != "h11":
          raise
      raise RequestValidationError(
          f"{request} is not sendable: its body does not match its "
          f"Content-Length header",
      ) from None
  ```
  The test passes with it in both modes, on 2.0.0 and 2.18.1; the full suite passes on both.
- Where:     `translate_errors`, lines 114-134
- Type:      bug
- Severity:  low
- Problem:   Elsewhere entry errors.transport-E1, confirmed. A body that does not match a caller's `Content-Length` header raises `h11._util.LocalProtocolError`. It is not an `httpx2` error, so it is not translated and `except EndpointError` misses it.
- Evidence:  Loopback server, httpx2 2.0.0 and 2.18.1, whole and streamed.
  ```python
  for n in ("1", "100"):
      api.request("POST", "/post", bytes, body=b"abcdef",
                  options=RequestOptions(headers={"Content-Length": n}))
  ```
  ```
  h11._util LocalProtocolError, isinstance EndpointError: False, Too much data for declared Content-Length
  h11._util LocalProtocolError, isinstance EndpointError: False, Too little data for declared Content-Length
  ```
- Fix:       In `translate_errors`, `import h11` beside `import httpx2` (h11 comes with `httpx2` through `httpcore2`), then:
  ```python
  except h11.LocalProtocolError:
      # HTTPX passes h11's own through while it writes a body.
      raise RequestValidationError(
          f"{request} is not sendable: its body does not match its "
          f"Content-Length header",
      ) from None
  ```
- Trade-off: The raw error becomes `RequestValidationError`, which is not retried (the raw one was not either). The code now imports a dependency of a dependency. h11's text is not passed on. Full `tests` and `examples`, ruff and mypy pass.
- Test:
  ```python
  @pytest.mark.parametrize("length", ["1", "100"])
  def test_a_wrong_content_length_is_refused(mode, server, length):
      options = RequestOptions(headers={"Content-Length": length})
      # make the POST above in both modes
      with pytest.raises(RequestValidationError, match="Content-Length"):
          ...
  ```

## transports.httpx_messages-03: The refusal of a bad URL can quote part of its password
- Verdict:   confirmed -- HTTPX's text and the `__cause__` hold `'pa'`; with the fix neither does
- Final severity: low
- Correction: Needs both changes: this one, and messages.origins-01 with its corrected first line `r"^([^/?#@:]*:/+|//)?"`, which owns what `str(request)` shows. Together, `http://user:SEC/RET@h.test/x` (also with `#` and `?`) gives `GET http://h.test/x is not sendable`, with no cause. Add the `#` URL and `caught.value.__cause__ is None` to the test.
- Where:     `translate_errors`, lines 133-134
- Type:      bug
- Severity:  low
- Problem:   For a URL whose password holds an unencoded `/` or `#`, HTTPX reads the start of the password as the port and quotes it. The message goes into the error text and the `__cause__`. This is apart from messages.origins-01, which is about `str(request)`.
- Evidence:
  ```python
  HTTPXTransport().send(Request("GET", "http://user:pa/ss@h.test/x"))
  ```
  ```
  RequestValidationError GET http://user:pa/ss@h.test/x is not sendable: Invalid port: 'pa'
  ```
  `'pa'` is the first part of the password `pa/ss`.
- Fix:       Before the existing raise:
  ```python
  except httpx2.InvalidURL as exc:
      if "@" in request.url:
          # HTTPX quotes the part it refuses, which may be a password.
          raise RequestValidationError(f"{request} is not sendable") from None
      raise RequestValidationError(f"{request} is not sendable: {exc}") from exc
  ```
- Trade-off: An invalid URL with an `@` anywhere, path or query included, loses the reason and the cause. Without `@` the message is unchanged (checked with `http://h.test:port/`). The full URL in `str(request)` is fixed by messages.origins-01. Full `tests` and `examples`, ruff and mypy pass.
- Test:
  ```python
  def test_a_refused_url_does_not_show_its_password():
      with pytest.raises(RequestValidationError) as caught:
          HTTPXTransport().send(Request("GET", "http://user:pa/ss@h.test/x"))
      assert "'pa'" not in str(caught.value)
  ```

## transports.httpx_messages-04: A transport that made and closed its own client says to lend it an open one
- Verdict:   confirmed -- a transport that lent nothing says "lend it an open one"; the shorter text is true in both cases
- Final severity: low
- Where:     `check_open`, lines 43-46
- Type:      contract
- Severity:  low
- Problem:   `check_open` runs for the transport's own client too. Closing a `Client` closes its transport, so a second `Client` sharing it, or direct use after `close()`, is told to "lend it an open one" though nothing was lent.
- Evidence:
  ```python
  t = HTTPXTransport(); t.close(); t.send(Request("GET", url))
  ```
  ```
  ConfigurationError the transport's HTTPX client is closed; lend it an open one
  ```
- Fix:       Drop the advice: `"the transport's HTTPX client is closed"`.
- Trade-off: Someone who did lend a client loses the hint. No test matches the removed words (full `tests` pass).
- Test:
  ```python
  def test_a_closed_transport_says_so():
      transport = HTTPXTransport()
      transport.close()
      with pytest.raises(ConfigurationError, match="closed$"):
          transport.send(Request("GET", "https://a.test/"))
  ```

## transports.httpx_messages-05: No test covers a response header that arrives twice
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it
- Final severity: low
- Where:     `build_response`, line 53 (and `build_head`, line 90)
- Type:      test
- Severity:  low
- Problem:   `raw.headers.items()` joins repeated headers with ", ". Changing to `multi_items()` keeps only the last value, and every test passes. A repeated `Link` header would then lose a page relation.
- Evidence:  Mutation 36 survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None; it is one test, which passes on the current code and fails on the mutant (run).
- Test:
  ```python
  def test_a_repeated_header_keeps_every_value():
      mock = httpx2.MockTransport(lambda request: httpx2.Response(
          200, headers=[("Link", "<a>; rel=prev"), ("Link", "<b>; rel=next")],
      ))
      found = HTTPXTransport(transport=mock).send(Request("GET", "https://a.test/"))
      assert found.headers["link"] == "<a>; rel=prev, <b>; rel=next"
  ```

## transports.httpx_messages-06: No test reads the headers of a stream
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it
- Final severity: low
- Where:     `build_head`, line 90
- Type:      test
- Severity:  low
- Problem:   `build_head` can drop every header and the tests pass. Redirects of a stream read `Location` from these headers (`engine/hops.py`), and callers read them from `Stream.response`.
- Evidence:  Mutation 41 survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None; one test, run against the current code (passes) and the mutant (fails).
- Test:
  ```python
  def test_a_stream_has_the_headers_that_came(server):
      with HTTPXTransport() as transport:
          with transport.stream(Request("GET", f"{server.url}/get")) as stream:
              assert stream.response.headers["x-served-by"] == "loopback"
  ```

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 35 | 43 | `'if client.is_closed:' -> 'if False:'` | related | caught | - |
| 36 | 53 | `'{k.lower(): v for k, v in raw.headers.items()},\n        cont' -> 'dict(raw.headers.multi_items()),\n       '` | related, then full `tests` | survived | httpx_messages-05 |
| 37 | 57 | `'elapsed     = read_elapsed(raw),' -> 'elapsed     = None,'` | related | caught | - |
| 38 | 58 | `'cacheable   = not adds_cookie(raw, request),' -> 'cacheable   = True,'` | related | caught | - |
| 39 | 69 | `'return raw.request.headers.get("cookie", own) != own' -> 'return "cookie" in raw.request.headers'` | related | caught | - |
| 40 | 80 | `'except RuntimeError:' -> 'except KeyError:'` | related | caught | - |
| 41 | 88 | `'headers     = {k.lower(): v for k, v in raw.headers.items()}' -> 'headers     = {},\n        request     = '` | related, then full `tests` | survived | httpx_messages-06 |
| 42 | 116 | `'except httpx2.TimeoutException as exc:' -> 'except () as exc:'` | related | caught | - |
| 43 | 120 | `'if "header" in str(exc).lower():' -> 'if False:'` | related | caught | - |
| 44 | 120 | `'if "header" in str(exc).lower():' -> 'if True:'` | related | caught | - |
| 45 | 125 | `'is not valid HTTP") from None' -> 'is not valid HTTP") from exc'` | related, then full `tests` | survived | Not needed: this branch is for errors that are not about a header, and h11's text for them quotes no value. |
| 46 | 123 | `'check for a line break in its value",\n            ) from Non' -> 'check for a line break in its value",\n  '` | related | caught | - |
| 47 | 126 | `'except UnicodeEncodeError:' -> 'except ():'` | related | caught | - |
| 48 | 129 | `'can write",\n        ) from None' -> 'can write",\n        ) from Exception()'` | related, then full `tests` | survived | `UnicodeEncodeError` prints one character and its position, not the header's value. Too little to pin. |
| 49 | 131 | `'except (httpx2.HTTPError, httpx2.StreamError)' -> 'except (httpx2.HTTPError,)'` | related | caught | - |
| 50 | 133 | `'except httpx2.InvalidURL as exc:' -> 'except () as exc:'` | related | caught | - |
| 51 | 143 | `'if not request.params:\n        return request.url' -> 'if not request.params:\n        return re'` | related, then full `tests` | survived | Same request on the wire: HTTPX does not send a fragment. |
| 52 | 145 | `'url    = request.url.partition("#")[0]' -> 'url    = request.url'` | related | caught | - |
| 53 | 146 | `'joiner = "&" if "?" in url else "?"' -> 'joiner = "?"'` | related | caught | - |
| 54 | 147 | `', quote_via=quote)' -> ')'` | related, then full `tests` | survived | `+` and `%20` both decode to a space in a query, and a literal `+` is `%2B` either way. Nothing promises `%20`. |
| 55 | 156 | `'"headers": dict(request.headers),' -> '"headers": {},'` | related | caught | - |
| 56 | 159 | `'if request.content is not None:' -> 'if request.content:'` | related, then full `tests` | survived | Same on the wire: httpx2 builds the same headers for `content=None` and `content=b""` (checked for GET and POST). |
| 57 | 162 | `'kwargs["files"] = list(request.files)' -> 'pass'` | related | caught | - |
| 58 | 165 | `'None if isinf(request.timeout) else request.timeout' -> 'request.timeout'` | related | caught | - |
| 59 | 165 | `'kwargs["timeout"] = ' -> 'kwargs["_"] = None; del kwargs["_"]; _ ='` | related | caught | - |

"related" is `tests/test_*.py` for: transports, sessions, settings, httpx_mock, security, client, properties, failures, execution, reliability, error_base. The unmutated copy passed them (633 tests).

## Considered and kept
- `LocalProtocolError` is split on the word "header". HTTP/2 also raises it for an ended connection (recorded decision).
- `complete_url` encodes the query itself instead of passing `params=` (recorded decision).
- A negative or NaN `timeout` raises a raw `ValueError` from the socket. messages.options-01 owns it: the client's own settings are already checked.
- `build_head` sets no `elapsed` or `cacheable`. HTTPX has no time for an open response, and a stream is never stored.
- A lent client's own `headers`, `cookies` and `auth` also go to other origins. They are the session's settings, set by the caller, and the credential guarantee is about Endpoint's.
- `adds_cookie` compares the sent `Cookie` header with the request's. `tests/test_sessions.py` covers it, and mutation 39 was caught.

## Unproven
- HTTP/2 was not run (`h2` is not installed), so the "header" split for it was not checked.
