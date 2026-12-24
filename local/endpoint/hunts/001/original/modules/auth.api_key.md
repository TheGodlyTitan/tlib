# auth.api_key
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## auth.api_key-01: A query key is sent beside a parameter of the same name
- Verdict:   confirmed -- the proposed test fails today, because the caller's `key` is sent beside the client's; with the fix only the client's is
- Final severity: low
- Correction: None to the code. The full suite passes with it. One run failed on `test_a_slow_answer_times_out_and_is_repeated`, a timing test that has nothing to do with keys; it passed when run again.
- Where:     `ApiKeyAuth.apply`, lines 50-53
- Type:      bug
- Severity:  low
- Problem:   With `location="query"` the key is appended to `request.params` without looking there. A client `params`, a per-call `params` or `RequestOptions(params=...)` with the same name gives the name twice. Which value wins is up to the server. In a header the key replaces the caller's value. I-042 fixed only a key already inside the URL.
- Evidence:
  ```python
  q = ApiKeyAuth("MINE", "api_key", "query")
  t = MockTransport([Route("GET", "/x", 200, {})])
  Client(host="https://a.test", transport=t, auth=q).request("GET", "/x", dict, params={"api_key": "OTHER"})
  print(t.last.query)
  ```
  Output on 3.12 and 3.14: `(('api_key', 'OTHER'), ('api_key', 'MINE'))`. Client `params` and `options.params` give the same. A header passed as `x-api-key: OTHER` is replaced: `{'X-Api-Key': 'MINE'}`.
- Fix:       Replace, as a header does. A key inside the URL still wins, as now.
  ```python
  from dataclasses import dataclass, replace
  ...
  params = [pair for pair in request.params if pair[0] != self.name]
  return replace(request, params=(*params, (self.name, self.key)))
  ```
  Tested alone: `tests` passes on 3.12 and 3.14, `examples` passes, ruff and mypy are clean.
- Trade-off: A caller's parameter with the key's name is now dropped. Against a server that reads the first value, a per-call override works today and would stop. Old and new output compared: a repeated caller name (`api_key=1&api_key=2&api_key=MINE` becomes `api_key=MINE`), an identical pair or `apply` run twice (two becomes one). Unchanged: other names, another letter case, a key in the URL (an extra param of that name is still sent beside it), an empty key in the URL. `apply` takes about 5.6 us before and 5.7 us after (100,000 calls, best of 7). No public signature changes.
- Test:      A client with `params={"key": "other"}` and `ApiKeyAuth("K", "key", "query")` sends `(("key", "K"),)`.

## auth.api_key-02: Construction errors are not documented
- Verdict:   confirmed -- both classes raise when built and neither docstring says so
- Final severity: low
- Where:     `ApiKeyAuth` docstring, lines 19-27; also `BearerAuth` in `auth/bearer.py`, lines 19-25
- Type:      contract
- Severity:  low
- Problem:   Both classes raise `ConfigurationError` when built, and neither says so. `BasicAuth` does. The docstring standard asks for violated preconditions under `Raises`.
- Evidence:  `api_key.py` lines 34-40 and `bearer.py` lines 31-32 raise; `basic.py` lines 22-26 has a `Raises` section. `references/docs.md`, "Raises".
- Fix:       Add to each class docstring:
  ```
  Raises
  ------
  `ConfigurationError`
      If the key is empty, or `location` is neither ``header`` nor
      ``query``.
  ```
  For `BearerAuth`: "If the token is empty." If auth.basic-01 is taken, add "or not text" to both. Tested alone: `tests`, ruff and mypy pass.
- Trade-off: None. Docstrings only; checked with the suite, which includes the docs tests.
- Test:      None needed.

## auth.api_key-03: Nothing tests which URL query names count
- Verdict:   confirmed -- mutations 12 to 15 rerun: each passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `ApiKeyAuth.apply`, lines 50-51
- Type:      test
- Severity:  low
- Problem:   The tests only use a URL that names exactly the key's parameter. A change to a substring test would send `?monkey=1` with no key, and the suite would pass.
- Evidence:  Mutations 12 to 15 below survive the full `tests` folder and `examples`.
- Fix:       Add:
  ```python
  @pytest.mark.parametrize("query, added", [
      ("monkey=1", True), ("KEY=1", True), ("key=", False), ("k%65y=1", False),
  ])
  def test_only_the_named_parameter_counts(query, added):
      request = Request("GET", f"https://x.test/?{query}")
      applied = ApiKeyAuth("K", "key", "query").apply(request)
      assert (("key", "K") in applied.params) is added
  ```
  Run against the module it passes (4 tests), and it fails under each of mutations 12, 13, 14 and 15.
- Trade-off: None. A new test only.
- Test:      This is the test.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 6 | Module raises on import (setup check) | tests | caught | |
| 2 | 30 | Default name `X-API-Token` | tests | caught | |
| 3 | 31 | Default location `query` | tests | caught | |
| 4 | 17 | Not frozen | tests | caught | |
| 5 | 17 | Not slotted | tests, examples | survived | Only memory use; not behaviour |
| 6 | 34 | No empty-key check | tests | caught | |
| 7 | 36 | No location check | tests | caught | |
| 8 | 39 | Error message omits the given location | tests, examples | survived | Wording only |
| 9 | 48 | Header branch never taken | tests | caught | |
| 10 | 49 | Wrong header value | tests | caught | |
| 11 | 51 | URL check removed | tests | caught | |
| 12 | 51 | `keep_blank_values=False` | tests, examples | survived | auth.api_key-03 |
| 13 | 51 | Substring test on the query text | tests, examples | survived | auth.api_key-03 |
| 14 | 51 | Names not percent-decoded | tests, examples | survived | auth.api_key-03 |
| 15 | 51 | Names compared without case | tests, examples | survived | auth.api_key-03 |
| 16 | 53 | Key replaces all params | tests, examples | caught by examples (FRED) | |
| 17 | 56 | `repr` shows the key | tests | caught | |
| 18 | 56 | `repr` omits the name | tests, examples | survived | Wording only |

## Considered and kept
- A URL that names the parameter keeps its value, even an empty or stale one. The docstring and I-042 give the reason: some APIs put the caller's key in their links.
- `location` is `str`, not `Literal`. A wrong value raises at construction, and `Literal` would break callers that pass a `str` variable.
- `name` is not checked. An empty name is a clear mistake at the call site, and no caller builds it from data.
- `repr` omits `location`. It holds no secret and nothing reads it.
- `key` has no `Attributes` entry. The standard gives one only where the name is not enough.
- A key that is not `str` (for example pydantic `SecretStr`) is sent as `**********`: see auth.basic-01.

## Unproven
- An API might put a redacted placeholder key in its next links. The client's key would then not be sent. A named API that does this would settle it.
