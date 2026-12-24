# engine.hops
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 3 revised, 0 rejected

## engine.hops-01: A response fetched after a renewal is cached under the refused credential's key
- Verdict:   revised -- reproduced on 3.12 and 3.14, but it needs no change of its own
- Final severity: low
- Correction: Fixed by the corrected engine.exchange-01, which compares the key with the request that was answered. It also covers a renewal by another thread, and `Response.cacheable` keeps its one meaning (a cookie). Keep this test. The cost stays: a renewed call is not stored. For an ordinary token nothing is lost, since the old key was never used again.
- Owner: engine.exchange-01
- Where:     `follow_hops`, lines 105-116
- Type:      bug
- Severity:  low
- Problem:   `exchange` builds the cache key with the credentials as they are before the call. After a 401 and a renewal, the request goes out with other credentials, but the reply is still stored, or a stored body returned on 304, under the old key. For an OAuth token the old key is dead, so it is a wasted entry. Where `refresh` switches between accounts (a key pool), the first account later reads the second account's body through a 304, if the API numbers ETags per user.
- Evidence:
  ```python
  import httpx2
  from endpoint import Client, MemoryCache
  from endpoint.transports import HTTPXTransport

  class Pool:
      token = "A"
      def apply(self, r): return r.with_headers({"Authorization": self.token})
      def refresh(self, response): self.token = "B"; return True

  auth, revoked = Pool(), {"A"}
  def handler(r):
      t = r.headers["authorization"]
      if t in revoked: return httpx2.Response(401)
      if r.headers.get("if-none-match") == '"1"': return httpx2.Response(304, headers={"etag": '"1"'})
      return httpx2.Response(200, headers={"etag": '"1"'}, json={"owner": t})

  class Api(Client): HOST = "https://api.test"
  api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(handler))),
            auth=auth, cache=MemoryCache())
  print(api.request("GET", "/me", dict))
  auth.token = "A"; revoked.clear()
  print(api.request("GET", "/me", dict))
  ```
  Output (second call is signed as A):
  ```
  {'owner': 'B'}
  {'owner': 'B'}
  ```
- Fix:       A reply that followed a renewal is not cacheable. `exchange` then does not store it, and asks again without the validator after a 304.
  ```python
              if renewed:
                  # The cache key was made with the refused credentials.
                  cacheable = False
                  continue
  ```
  Tested: full suite, ruff, mypy pass. The script prints `{'owner': 'A'}` for the second call.
- Trade-off: The reply to a renewed call is not stored, so the next call fetches it again in full. A renewed call that had a saved entry and got 304 costs one more request: `[('0','"1"'), ('1','"1"')]` becomes `[('0','"1"'), ('1','"1"'), ('1',None)]`. `Response.cacheable` reads False on such a reply. It does not cover another thread renewing between the key being made and the request being signed.
- Test:      The script above: assert the second call returns A's body.

## engine.hops-02: A redirect to a bad port raises `RequestValidationError` after the request was sent
- Verdict:   revised -- reproduced on 3.12 and 3.14; the fix is right for a port, but the title of the problem is wider than the fix
- Final severity: low
- Correction: After the fix, other addresses HTTPX2 refuses still raise `RequestValidationError` after the first request: `https://256.256.256.256/`, `https://[v1.x]/`, a URL holding a control character, and one that is too long. They are rarer, and only the transport knows them, so the port check is enough. Do not claim more in the docstring. More trade-offs: `:-1` and `: 80` (a space) are no longer followed either; HTTPX2 accepts both today.
- Where:     `redirect_request`, lines 147-150
- Type:      bug
- Severity:  low
- Problem:   From errors.request-E1. A `Location` with a port that is not a number is followed, and the transport refuses it with `RequestValidationError`, which is documented as never leaving the process. On a 303 the `POST` has already been made. The docstring says "A malformed address is not followed."
- Evidence:  `MAX_REDIRECTS = 3`, handler answers `303` with `Location: https://other.test:notaport/`, over `HTTPXTransport(httpx2.MockTransport)`:
  ```
  RequestValidationError GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' ['POST']   # ['POST'] = already sent
  ```
- Fix:       Read the port inside the existing `try`.
  ```python
  from urllib.parse import urljoin, urlsplit

      try:
          url = urljoin(request.url, location)
          urlsplit(url).port  # noqa: B018  # Raises for a port that is not one.
      except ValueError:
          return None
  ```
  Tested: full suite, ruff, mypy pass. The call now raises `HTTPStatusError ... returned 303`.
- Trade-off: A port outside 0-65535 (`:99999`) is now not followed either; before, it went to the transport. Other odd addresses (`https://`, `https://a..b/`, `https://%zz/`) behave as before.
- Test:      A 303 to `https://other.test:notaport/` raises `HTTPStatusError` with status 303.

## engine.hops-03: Nothing checks that a second expiry renews again
- Verdict:   confirmed -- the mutant passes the full suite on 3.14, and the test fails on it. Any client with expiring OAuth tokens needs a second renewal, for example a GitHub App's user token, which lasts eight hours
- Final severity: medium
- Where:     `follow_hops`, line 88 (`seen = runtime.renewal.count`)
- Type:      test
- Severity:  medium
- Problem:   If `seen` is wrong, `renew` believes another call already renewed and never calls `refresh` again after the first time. Every OAuth client would fail at the second expiry. Every test renews once only.
- Evidence:  Mutation `seen = 0` passes all 1603 tests.
- Fix:       (`Token` and `OK` come from `tests/test_renewal.py`.)
  ```python
  EXPIRED = Route("GET", "/books/1", 401)

  def test_each_expiry_renews(mode):
      auth    = Token()
      library = mode.library(mode.mock(EXPIRED, OK, EXPIRED, OK), {"auth": auth})
      for _ in range(2):
          mode.run(lambda: library.books.get(1))
      assert auth.number == 2
  ```
  Passes on the snapshot; fails on the mutant (`assert 1 == 2`).
- Trade-off: None: a new test only; full suite and ruff pass with it.
- Test:      The one above.

## engine.hops-04: Nothing checks that a 303 drops the query and the upload
- Verdict:   revised -- both mutants pass the full suite and the test catches both, but no real caller meets it
- Final severity: low
- Correction: Severity low. It takes a `POST` answered by a 303 to another host, redirects on, and a secret in a client's query defaults. The examples that follow redirects keep no secret there, and a key added by `ApiKeyAuth(..., "query")` is never part of `request.params`. The test is right as written.
- Where:     `redirect_request`, lines 162-170
- Type:      test
- Severity:  medium
- Problem:   If `params = ()` is lost, the query of a `POST`, including a client-wide `QUERY` key, goes to the address in `Location`, which may be another host. If `files = None` is lost, the upload is sent there too.
- Evidence:  Removing either line passes all 1603 tests. The GET branch is tested (line 154), the 303 branch is not.
- Fix:
  ```python
  def test_a_303_drops_the_query_and_the_upload(mode):
      transport = mode.mock(
          Route("POST", "/books", 303, b"", {"Location": "https://cdn.test/x"}),
          routes=[Route.json("GET", "/x", {})],
      )
      library = mode.library(transport, {}, MAX_REDIRECTS=1)
      mode.run(lambda: library.request(
          "POST", "/books", dict, params={"q": "1"}, body={"a": b"x"},
          media_type="multipart/form-data",
      ))
      assert (transport.calls[1].query, transport.calls[1].files) == ((), None)
  ```
  Passes on the snapshot; fails on both mutants.
- Trade-off: None: a new test only; full suite and ruff pass with it.
- Test:      The one above.

## engine.hops-05: Nothing checks a redirected HEAD, or a 401 the call accepts
- Verdict:   confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant
- Final severity: low
- Where:     `redirect_request` line 153; `follow_hops` line 108
- Type:      test
- Severity:  low
- Problem:   HEAD could stop following 301, 302, 307 and 308, and a call that accepts 401 as success could renew and resend, with no test failing.
- Evidence:  Mutations `(OpMethod.GET,)` and dropping `not call.accepts(401) and` pass all 1603 tests.
- Fix:
  ```python
  def test_a_head_follows_a_307(mode):
      transport = mode.mock(
          Route("HEAD", "/books/1", 307, b"", {"Location": "/x"}),
          routes=[Route("HEAD", "/x", 200)],
      )
      library = mode.library(transport, {}, MAX_REDIRECTS=1)
      mode.run(lambda: library.request("HEAD", "/books/1", Response))
      assert len(transport.calls) == 2

  def test_an_accepted_401_renews_nothing(mode):
      auth      = Token()
      transport = mode.mock(routes=[Route("GET", "/x", 401)])
      library   = mode.library(transport, {"auth": auth})
      request   = Request("GET", "https://library.test/x")
      run       = run_sync if mode is BLOCKING else run_async
      mode.run(lambda: run(library.runtime, Call(request, lambda s: s == 401)))
      assert auth.refused == []
  ```
  Both pass on the snapshot and fail on their mutant.
- Trade-off: None: new tests only; full suite and ruff pass with them.
- Test:      The two above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 88 | `seen = 0` | tests (all) | survived | hops-03 |
| 2 | 107 | drop `signed` from the 401 condition | tests (all) | caught | - |
| 3 | 107 | drop `not renewed` | tests (all) | caught (suite hangs) | - |
| 4 | 108 | drop `not call.accepts(401)` | tests (all) | survived | hops-05 |
| 5 | 108 | drop `request.is_replayable` | tests (all) | caught | - |
| 6 | 111 | do not read a refused stream | tests (all) | caught | - |
| 7 | 118 | `cacheable = head.cacheable` | tests (all) | caught | - |
| 8 | 120 | `remaining >= 0` | tests (all) | caught | - |
| 9 | 120 | follow an accepted redirect | tests (all) | caught | - |
| 10 | 124 | return without `cacheable=False` | tests (all) | caught | - |
| 11 | 128 | do not close a redirected stream | tests (all) | caught | - |
| 12 | 130 | keep `signed` off origin | tests (all) | caught | - |
| 13 | 131 | do not strip headers off origin | tests (all) | caught | - |
| 14 | 129 | compare with `call.request.url` | tests (all) | survived | Equivalent: once off origin, `signed` stays False and the headers are already gone |
| 15 | 42 | drop 307 and 308 | tests (all) | caught | - |
| 16 | 151 | follow any scheme | tests (all) | caught | - |
| 17 | 153 | HEAD treated as a mutation | tests (all) | survived | hops-05 |
| 18 | 154 | GET keeps `params` | tests (all) | caught | - |
| 19 | 155 | 302 redirects a POST | tests (all) | caught | - |
| 20 | 160 | 303 keeps `Content-Type` | tests (all) | caught | - |
| 21 | 166 | 303 keeps `params` | tests (all) | survived | hops-04 |
| 22 | 169 | 303 keeps `files` | tests (all) | survived | hops-04 |
| 23 | 189 | `left < -1` | tests (all) | caught | - |
| 24 | 191 | timeout is `left` | tests (all) | caught | - |
| 25 | 149 | catch `KeyError` for a bad URL | tests (all) | caught | - |

## Considered and kept
- errors.request-E1: confirmed, it is engine.hops-02.
- Credentials off origin: `signed` only ever goes from True to False, `auth.apply` acts on a copy (`outgoing`), and `request` never carries what it added. So a custom header or query key from `Auth` cannot follow a redirect.
- A secret in a client `HEADERS` entry with another name does cross origins. `docs/guides/authentication.md` and `CREDENTIAL_HEADERS` define what is stripped (see messages.origins).
- `same_origin` (urlsplit) against the address `httpx2` really connects to: 684 odd `Location` strings (backslashes, `@`, `%`, tabs, full-width and ideographic characters) gave no case where the first says "same" and the second goes elsewhere.
- The `Idempotency-Key` header stays on the GET after a 303. A GET ignores it.
- The 401 resend calls `on_request` again. That is right for a spending cap; the wording is engine.observers-01.
- A 401 resend does not spend a redirect or a retry. `renewed` limits it to one per attempt.

## Unproven
- A 303 drops only `Content-Type`. A caller's `Content-Encoding` or `Content-Language` goes out on the bodiless GET (seen with `httpx2.MockTransport`). No server or caller was found that this breaks.
