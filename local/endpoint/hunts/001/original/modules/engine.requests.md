# engine.requests
Verdict: needs work
Verified: 2026-12-23, 2 confirmed, 3 revised, 0 rejected

## engine.requests-01: `options.params` values reach the URL as their Python `repr`
- Verdict:   revised -- every output reproduced on 3.12 and 3.14; an incomplete part of I-005, but low, and the fix changes one more input that works today
- Final severity: low
- Correction: Severity low. The declared type is `str | None`, so a type checker refuses every value shown, and no example or guide passes one.
  Missing trade-off: an `IntFlag` value is sent as `3` today and would become `f=1&f=2`. Apply messages.query-01 first, which makes a flag one value.
  Smaller fix, without `query_scalar`, once engine.requests-02 is in:
  ```python
  extra = [
      pair for name, value in options.params.items() if value is not None
      for pair in encode_query(name, value, QueryStyle.REPEAT)
  ]
  ```
  Tested with engine.requests-02: `tests` and `examples` pass, and the test gives the expected pairs.
  Shared cause: `encode_query` is the one place that turns a value into text, and some paths do not use it. The others are clients.base-04 (client defaults), messages.query-02 (mapping keys) and codecs.csv_codec-01 (CSV cells). I-005 fixed the function, not every path to the wire.
- Where:     `build_call`, lines 112-118
- Type:      bug
- Severity:  medium
- Problem:   This is Elsewhere messages.options-E1. The values are not passed through `encode_query`, unlike every other query value. A list, a `bool` or an object is sent as Python text with no error. The declared type is `str | None`, but a caller whose values come from untyped data gets a wrong request. It is a path that the I-005 fix did not reach.
- Evidence:  Script, 3.14, `request("GET", "/x", dict, options=RequestOptions(params=p))` through `HTTPXTransport` over `httpx2.MockTransport`:

        {'id': [1, 2]}    -> https://a.test/x?id=%5B1%2C%202%5D
        {'f': True}       -> https://a.test/x?f=True
        {'f': object()}   -> https://a.test/x?f=%3Cobject%20object%20at%200x000001F8E52512D0%3E
        {'f': b'x'}       -> https://a.test/x?f=x

- Fix:       In `build_call`, and import `query_scalar`:

        extra = [
            pair for name, value in options.params.items() if value is not None
            for pair in encode_query(query_scalar(name), value, QueryStyle.REPEAT)
        ]

    Tried alone: 1603 passed, ruff and mypy clean.
- Trade-off: Output that works today and changes: a list or tuple repeats the name (`a=1&a=2`); a mapping becomes `a[b]=1`; an empty list or mapping is omitted, not sent as `[]` or `{}`, and still removes a declared parameter of that name; `False` becomes `false`; bytes and objects now raise `RequestValidationError`; an enum value or name is written as its value. Unchanged: `None`, text, numbers, non-text names. Cost: `build_call` with two params went from 7.3 to 9.6 us.
- Test:      `options=RequestOptions(params={"id": [1, 2], "f": True})` gives `(("id","1"), ("id","2"), ("f","true"))`.

## engine.requests-02: An enum member used as a parameter name is sent as `Op.GTE`
- Verdict:   revised -- reproduced on 3.12 and 3.14; the fix belongs one level down, where it covers every caller
- Final severity: low
- Correction: A declared operation has the same fault, which the fix as written misses: `Annotated[int, Query(Op.GTE)]` sends `Op.GTE=3`. Convert the name in `encode_query` in `messages/query.py`, as its first statement, and change nothing in `direct_call`:
  ```python
  name = query_scalar(name)
  ```
  Tested alone: `tests` and `examples` pass; `params={Op.GTE: 5}` and the declared parameter both send `gte`. This finding owns the line, though it is in `messages.query`. It fits with messages.query-01 and -02.
  Also covers an enum member as an alias, `Query(alias=K.GTE)`, sent as `K.GTE=1` today: rerun on the combined copy, it sends `gte=1`.
- Where:     `direct_call`, lines 172-175 (`build_call` lines 112-115 for `options.params`)
- Type:      bug
- Severity:  low
- Problem:   This is Elsewhere messages.query-E1. A `class Op(str, Enum)` member is a `str`, so a type checker accepts it, but `urlencode` writes `str(name)`. No example does this.
- Evidence:  Script, 3.14:

        class Op(str, Enum): GTE = "gte"
        api.request("GET", "/x", dict, params={Op.GTE: 5})
        api.request("GET", "/x", dict, options=RequestOptions(params={Op.GTE: "5"}))

        https://a.test/x?Op.GTE=5   (both)

- Fix:       In `direct_call`, and import `query_scalar`:

        pair for name, value in (params or {}).items() if value is not None
        for pair in encode_query(query_scalar(name), value, QueryStyle.REPEAT)

    The `options.params` half is fixed by engine.requests-01. Tried alone: 1603 passed, ruff and mypy clean.
- Trade-off: A non-`str` enum name (`class K(Enum)`) is written as its value, not `K.A`. Plain text and number names are unchanged. Timing did not change beyond noise (about 18-22 us for two params, before and after).
- Test:      `params={Op.GTE: 5}` gives `(("gte", "5"),)`.

## engine.requests-03: A client's `Content-Type` header replaces the body's own type, so uploads break
- Verdict:   revised -- reproduced on 3.12 and 3.14; medium holds, with a named API; the fix can be simpler
- Final severity: medium
- Correction: A named API: Drupal's JSON:API needs `application/vnd.api+json` for ordinary bodies and `application/octet-stream` for a file upload (its page "File Uploads"). A client with the first in `HEADERS` sends the upload under the wrong type, whatever `media_type` says. The minecraft example itself sets no `Content-Type` in `HEADERS`, so it does not meet this.
  Same behavior, one merge instead of three, in `build_call`:
  ```python
  typed: dict[str, str | None] = {}
  if files is not None:
      # The transport writes it, with the boundary the body needs.
      typed = {"Content-Type": None}
  elif content is not None:
      typed = {"Content-Type": media}
  if media == JSON_MEDIA:
      # A client may name its own kind of JSON.
      merged = merge_headers(typed, runtime.headers)
  else:
      merged = merge_headers(runtime.headers, typed)
  ```
  Tested alone: `tests` and `examples` pass, and the output equals that of the fix as written on 30 combinations of client header and body. The header table in `docs/architecture.md` does not mention a body's type, so add a row for it.
- Decision: Should the type of a body that is not JSON win over a `Content-Type` in the client's headers? Today the client's wins, and no page says so.
- Where:     `build_call`, lines 89-90
- Type:      bug
- Severity:  medium
- Problem:   `runtime.headers` is merged over the generated `Content-Type`. A client with `HEADERS = {"Content-Type": "application/json"}` (a common habit, and JSON:API clients must send their own type) then labels a form body as JSON, and sends a multipart body with no boundary. The server cannot read either one. It hits any such client that also declares an upload, as the minecraft example does for the server icon.
- Evidence:  Script, 3.14:

        class A(Client): HEADERS = {"Content-Type": "application/json"}
        a = A(host="https://a.test", transport=HTTPXTransport(c))   # c records content-type and body
        a.request("POST", "/x", dict, body={"a": 1}, media_type=FORM_MEDIA)
        a.request("POST", "/x", dict, body={"f": b"x"}, media_type="multipart/form-data")

        ('application/json', b'a=1')
        ('application/json', b'--93883b4c3e2f53917562ad337d0c4b42\r\nContent-Disposition: for')

- Fix:       In `build_call`, replace `merged = merge_headers(typed, runtime.headers)`:

        client = runtime.headers
        if files is not None:
            # The transport writes it, with the boundary the body needs.
            client = merge_headers(client, {"Content-Type": None})
        elif media != JSON_MEDIA:
            client = merge_headers(client, typed)
        merged = merge_headers(typed, client)

    Tried alone: 1603 passed, ruff and mypy clean. The two calls then send `application/x-www-form-urlencoded` and `multipart/form-data; boundary=...`.
- Trade-off: A client `Content-Type` still applies to JSON bodies and to requests without a body. It no longer applies to a body with a non-default media type (`application/merge-patch+json`, `text/plain`, raw bytes with `image/png`), or to multipart, including an all-`None` one. An operation's or a call's own header still wins. Because `Body()` defaults to JSON, a declared `media_type="application/json"` is still replaced, as today. Timing did not change beyond noise.
- Test:      The script above, asserting each header starts with the declared media type.

## engine.requests-04: No test shows that another origin gets no default query or client credential
- Verdict:   confirmed -- both mutants pass the full suite on 3.14, and the test fails on both. `docs/guides/authentication.md` promises it for credentials and the docstring of `direct_call` for the query, and a call to an upload URL that an API returns, as with Slack's `files.getUploadURLExternal`, depends on it
- Final severity: medium
- Where:     `direct_call`, lines 188 and 191
- Type:      test
- Severity:  medium
- Problem:   Two one-line changes leak a secret to a foreign host and the suite still passes. With `defaults = True`, the client's `params` (an API key in the query) go along. Without `without_credentials()`, a client `Authorization` header goes along.
- Evidence:  Mutations 18 and 19 below survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None: a test only. It passes on the unchanged source on 3.12 and 3.14.
- Test:

        def test_another_origin_gets_no_default_query_or_client_credential():
            t = MockTransport([Route.json("GET", "/y", {})])
            api = Client(host="https://a.test", transport=t, params={"api_key": "secret"},
                         headers={"Authorization": "secret"})
            api.request("GET", "https://b.test/y", dict)
            assert t.last.query == ()
            assert "Authorization" not in t.last.headers

## engine.requests-05: No test follows a relative link under a host with a path, or a bad link with a password
- Verdict:   confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant
- Final severity: low
- Where:     `follow_call`, lines 217 and 220
- Type:      test
- Severity:  low
- Problem:   `follow("x")` on host `https://a.test/api` could drop `/api`, and the error for a bad link could print its password, with the suite still passing.
- Evidence:  Mutations 21 and 23 below survived the full `tests` folder.
- Fix:       Add the tests. No source change.
- Trade-off: None: tests only. Both pass on the unchanged source on 3.12 and 3.14.
- Test:      With `client` as in engine.bodies-03:

        def test_a_relative_link_stays_under_the_hosts_path():
            api, t = client(Route.json("GET", "/api/x", {}))
            api.follow("x", dict)
            assert t.last.path == "/api/x"

        def test_a_bad_link_is_reported_without_its_password():
            api, _ = client()
            with pytest.raises(RequestValidationError) as caught:
                api.follow("//user:hunter2@[", dict)
            assert "hunter2" not in str(caught.value)

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 88 | `{"Content-Type": media}` to `{}` | full `tests` | caught |  |
| 2 | 90 | `merged = merge_headers(merged, headers)` to `pass` | full `tests` | caught |  |
| 3 | 91 | `merged = merge_headers(merged, options.headers)` to `pass` | full `tests` | caught |  |
| 4 | 96 | `key = Headers(merged).get(runtime.idempotency_header)` to `key = None` | full `tests` | caught |  |
| 5 | 97 | `key is None and method.upper() not in IDEMPOTENT_METHODS` to `key is None and method not in IDEMPOTENT_METHODS` | full `tests` | survived | Only a lower-case method on a declared operation differs; that is Elsewhere messages.method-E1. |
| 6 | 101 | `elif key is not None: /         raise` to `elif False: /         raise` | full `tests` | caught |  |
| 7 | 110 | `defaults and pair[0] not in named` to `defaults` | full `tests` | caught |  |
| 8 | 110 | `defaults and pair[0] not in named` to `pair[0] not in named` | full `tests` | caught |  |
| 9 | 114 | `if value is not None /     ] /     declared` to `if True /     ] /     declared` | full `tests` | caught |  |
| 10 | 117 | `for pair in (*base, *query) if pair[0] not in options.params` to `for pair in (*base, *query)` | full `tests` | caught |  |
| 11 | 130 | `runtime.timeout if timeout is ... else timeout` to `runtime.timeout` | full `tests` | caught |  |
| 12 | 136 | `runtime.deadline if deadline is ... else deadline` to `runtime.deadline` | full `tests` | caught |  |
| 13 | 138 | `runtime.errors if errors is None else errors` to `runtime.errors` | full `tests` | caught |  |
| 14 | 171 | `check_response(response) /     query` to `query` | full `tests` | caught |  |
| 15 | 173 | `(params or {}).items() if value is not None` to `(params or {}).items()` | full `tests` | caught |  |
| 16 | 179 | `method.upper(), /         url,` to `method, /         url,` | full `tests` | caught |  |
| 17 | 186 | `signed    = signed and is_own,` to `signed    = is_own,` | full `tests` | caught |  |
| 18 | 188 | `defaults  = is_own,` to `defaults  = True,` | full `tests` | survived | engine.requests-04 |
| 19 | 189 | `errors    = errors, /     ) /     return call if is_own else call.without_credentials()` to `errors    = errors, /     ) /     return call` | full `tests` | survived | engine.requests-04 |
| 20 | 214 | `check_response(response) /     if not is_complete` to `if not is_complete` | full `tests` | survived | Only moves the error from before the request to after it. The same check is tested for `request`. |
| 21 | 217 | `urljoin(f"{runtime.base_url}/", url)` to `urljoin(runtime.base_url, url)` | full `tests` | survived | engine.requests-05 |
| 22 | 218 | `except ValueError: /             raise` to `except ZeroDivisionError: /             raise` | full `tests` | caught |  |
| 23 | 220 | `{hide_credentials(url)} is not` to `{url} is not` | full `tests` | survived | engine.requests-05 |
| 24 | 227 | `signed    = is_own, /         is_stream` to `signed    = True, /         is_stream` | full `tests` | survived | No effect: `without_credentials()` sets `signed` false for another origin anyway. |
| 25 | 229 | `defaults  = False,` to `defaults  = True,` | full `tests` | caught |  |
| 26 | 229 | `defaults  = False, /     ) /     return call if is_own else call.without_credentials()` to `defaults  = False, /     ) /     return call` | full `tests` | caught |  |

## Considered and kept
- `headers={}` as a default argument. It is only read: `merge_headers` builds a new dict.
- A client header such as `X-RapidAPI-Key` is sent to another origin. `docs/guides/authentication.md` says only four header names are stripped from hand-set headers.
- `follow_call` resolves a relative URL by RFC 3986, so `/items` drops the host's path prefix while `request("GET", "/items")` keeps it. A link a server sends already holds its own prefix.
- `follow_call` adds no client query defaults, so a signed link stays intact. The docstring says so.
- A client default named `ids` is not replaced by a bracket-style `ids[]` pair. No client or example declares both.

## Unproven
None.
