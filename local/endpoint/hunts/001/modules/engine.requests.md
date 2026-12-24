# Module: engine.requests

- Stage: verified
- File: endpoint/src/endpoint/engine/requests.py

## engine.requests-01: `options.params` values reach the URL as their Python `repr`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/requests.py:112-118`. `build_call`, lines 112-118
- Files: `endpoint/src/endpoint/engine/requests.py`, `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_execution.py`, `endpoint/src/endpoint/messages/__init__.py`
- Depends: engine.requests-02
- Status: open
- Question: none
- Note: none

### Problem

This is Elsewhere messages.options-E1 (this fault). The values are not passed through `encode_query`, unlike every other query value. A list, a `bool` or an object is sent as Python text with no error. The declared type is `str | None`, but a caller whose values come from untyped data gets a wrong request. It is a path that the I-005 fix did not reach.

### Evidence

Script, 3.14, `request("GET", "/x", dict, options=RequestOptions(params=p))` through `HTTPXTransport` over `httpx2.MockTransport`:

      {'id': [1, 2]}    -> https://a.test/x?id=%5B1%2C%202%5D
      {'f': True}       -> https://a.test/x?f=True
      {'f': object()}   -> https://a.test/x?f=%3Cobject%20object%20at%200x000001F8E52512D0%3E
      {'f': b'x'}       -> https://a.test/x?f=x

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/requests.py:111-119`:

```python
    ]
    extra = [
        (name, value) for name, value in options.params.items()
        if value is not None
    ]
    declared = [
        pair for pair in (*base, *query) if pair[0] not in options.params
    ]
    timeout  = options.timeout
```

### Context

- **Callers:** `build_call` is used at `endpoint/src/endpoint/engine/requests.py:177`, `endpoint/src/endpoint/engine/requests.py:223`, `endpoint/src/endpoint/operations/arguments.py:118`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.options-E1, below.
- **Related findings:** messages.query-01, clients.base-04, messages.query-02, codecs.csv_codec-01.

**messages.options-E1, seen from `messages.options`: `options.params` values reach the URL as their Python `repr`**

`build_call` (lines 112-118) puts `options.params` values straight into `Request.params`, without `encode_query` and without a type check. A list, a `bool` or any object is sent as its `repr`. Headers of the same declared type are refused when not text, and `request(params=...)` goes through `encode_query`. This looks like an incomplete fix of I-005. A caller whose values come from untyped data (`Any`) gets wrong requests with no error.

Verdict: confirmed -- covered by engine.requests-01

Loopback server, `request("GET", "/x", dict, options=RequestOptions(params=...))`, path received:

      {"id": [1, 2]}   -> /x?id=%5B1%2C%202%5D
      {"f": True}      -> /x?f=True
      {"f": object()}  -> /x?f=%3Cobject%20object%20at%200x0000017DDCCB1850%3E
      {"f": b"x"}      -> /x?f=x
      headers={"X": 2} -> RequestValidationError header 'X' must be text, got int

  A likely fix (not tried) is to pass each value through `encode_query`, as `direct_call` does.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.query-01, then engine.requests-02, then engine.requests-01. In another order an integer flag that is sent correctly today is split into its bits.
- engine.requests-01 owns the shared `encode_params` helper in `messages/query.py`. Its code is under clients.base-04, which uses it in phase 7.

**The verifier's correction. It wins over the first proposal below:**

Severity low. The declared type is `str | None`, so a type checker refuses every value shown, and no example or guide passes one.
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

**First proposal:**

In `build_call`, and import `query_scalar`:

      extra = [
          pair for name, value in options.params.items() if value is not None
          for pair in encode_query(query_scalar(name), value, QueryStyle.REPEAT)
      ]

  Tried alone: 1603 passed, ruff and mypy clean.

**Trade-offs and behavior changes:**

Output that works today and changes: a list or tuple repeats the name (`a=1&a=2`); a mapping becomes `a[b]=1`; an empty list or mapping is omitted, not sent as `[]` or `{}`, and still removes a declared parameter of that name; `False` becomes `false`; bytes and objects now raise `RequestValidationError`; an enum value or name is written as its value. Unchanged: `None`, text, numbers, non-text names. Cost: `build_call` with two params went from 7.3 to 9.6 us.

### Test

`options=RequestOptions(params={"id": [1, 2], "f": True})` gives `(("id","1"), ("id","2"), ("f","true"))`.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- every output reproduced on 3.12 and 3.14; an incomplete part of I-005, but low, and the fix changes one more input that works today Severity was medium when first reported.

## engine.requests-02: An enum member used as a parameter name is sent as `Op.GTE`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/requests.py:172-175`, `endpoint/src/endpoint/engine/requests.py:112-115`. `direct_call`, lines 172-175 (`build_call` lines 112-115 for `options.params`)
- Files: `endpoint/src/endpoint/engine/requests.py`, `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_execution.py`
- Depends: messages.query-01
- Status: open
- Question: none
- Note: none

### Problem

This is Elsewhere messages.query-E1 (this fault). A `class Op(str, Enum)` member is a `str`, so a type checker accepts it, but `urlencode` writes `str(name)`. No example does this.

### Evidence

Script, 3.14:

      class Op(str, Enum): GTE = "gte"
      api.request("GET", "/x", dict, params={Op.GTE: 5})
      api.request("GET", "/x", dict, options=RequestOptions(params={Op.GTE: "5"}))

      https://a.test/x?Op.GTE=5   (both)

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/requests.py:111-116`:

```python
    ]
    extra = [
        (name, value) for name, value in options.params.items()
        if value is not None
    ]
    declared = [
```

`endpoint/src/endpoint/engine/requests.py:171-176`:

```python
    check_response(response)
    query = [
        pair for name, value in (params or {}).items() if value is not None
        for pair in encode_query(name, value, QueryStyle.REPEAT)
    ]
    is_own = runtime.is_own_origin(url)
```

### Context

- **Callers:** `direct_call` is used at `endpoint/src/endpoint/clients/base.py:299`, `endpoint/src/endpoint/components/base.py:234`; `build_call` is used at `endpoint/src/endpoint/engine/requests.py:177`, `endpoint/src/endpoint/engine/requests.py:223`, `endpoint/src/endpoint/operations/arguments.py:118`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.query-E1, below.
- **Related findings:** messages.query-02, engine.requests-01.

**messages.query-E1, seen from `messages.query`: An enum member used as a parameter name is sent as `Op.GTE`**

`direct_call` and `build_call` pass the names in `params=` and `RequestOptions(params=...)` through as they are. The type is `Mapping[str, ...]`, and a `class Op(str, Enum)` member is a `str`, so a type checker accepts it. `urlencode` then writes `str(name)`, which is `Op.GTE`. A `StrEnum` is right. This is the top-level form of messages.query-02, but that fix does not reach it. No example does this.

Verdict: confirmed -- covered by engine.requests-02

Same on 3.12 and 3.14:

      from enum import Enum
      from endpoint import *
      from endpoint.testing import MockTransport, Route
      from endpoint.transports.httpx_messages import complete_url
      class Op(str, Enum): GTE="gte"
      class Api(Client): HOST="https://api.test"
      t=MockTransport([Route.json("GET","/x",{})]); api=Api(transport=t)
      api.request("GET","/x",dict,params={Op.GTE:5}); c=t.last
      print(c.query, complete_url(Request("GET","https://api.test/x",tuple(c.query))))
      api.request("GET","/x",dict,options=RequestOptions(params={Op.GTE:"5"}))
      print(t.last.query)

      ((<Op.GTE: 'gte'>, '5'),) https://api.test/x?Op.GTE=5
      ((<Op.GTE: 'gte'>, '5'),)

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.query-01, then engine.requests-02, then engine.requests-01. In another order an integer flag that is sent correctly today is split into its bits.

**The verifier's correction. It wins over the first proposal below:**

A declared operation has the same fault, which the fix as written misses: `Annotated[int, Query(Op.GTE)]` sends `Op.GTE=3`. Convert the name in `encode_query` in `messages/query.py`, as its first statement, and change nothing in `direct_call`:
```python
name = query_scalar(name)
```
Tested alone: `tests` and `examples` pass; `params={Op.GTE: 5}` and the declared parameter both send `gte`. This finding owns the line, though it is in `messages.query`. It fits with messages.query-01 and -02.
Also covers an enum member as an alias, `Query(alias=K.GTE)`, sent as `K.GTE=1` today: rerun on the combined copy, it sends `gte=1`.

**First proposal:**

In `direct_call`, and import `query_scalar`:

      pair for name, value in (params or {}).items() if value is not None
      for pair in encode_query(query_scalar(name), value, QueryStyle.REPEAT)

  The `options.params` half is fixed by engine.requests-01. Tried alone: 1603 passed, ruff and mypy clean.

**Trade-offs and behavior changes:**

A non-`str` enum name (`class K(Enum)`) is written as its value, not `K.A`. Plain text and number names are unchanged. Timing did not change beyond noise (about 18-22 us for two params, before and after).

### Test

`params={Op.GTE: 5}` gives `(("gte", "5"),)`.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14; the fix belongs one level down, where it covers every caller

## engine.requests-03: A client's `Content-Type` header replaces the body's own type, so uploads break

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/engine/requests.py:89-90`. `build_call`, lines 89-90
- Files: `endpoint/src/endpoint/engine/requests.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: Should the type of an uploaded or non-JSON body win over the client's `Content-Type` header? Recommended: Yes.
- Note: none

### Problem

`runtime.headers` is merged over the generated `Content-Type`. A client with `HEADERS = {"Content-Type": "application/json"}` (a common habit, and JSON:API clients must send their own type) then labels a form body as JSON, and sends a multipart body with no boundary. The server cannot read either one. It hits any such client that also declares an upload, as the minecraft example does for the server icon.

### Evidence

Script, 3.14:

      class A(Client): HEADERS = {"Content-Type": "application/json"}
      a = A(host="https://a.test", transport=HTTPXTransport(c))   # c records content-type and body
      a.request("POST", "/x", dict, body={"a": 1}, media_type=FORM_MEDIA)
      a.request("POST", "/x", dict, body={"f": b"x"}, media_type="multipart/form-data")

      ('application/json', b'a=1')
      ('application/json', b'--93883b4c3e2f53917562ad337d0c4b42\r\nContent-Disposition: for')

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/requests.py:88-91`:

```python
    typed  = {} if content is None else {"Content-Type": media}
    merged = merge_headers(typed, runtime.headers)
    merged = merge_headers(merged, headers)
    merged = merge_headers(merged, options.headers)
```

### Context

- **Callers:** `build_call` is used at `endpoint/src/endpoint/engine/requests.py:177`, `endpoint/src/endpoint/engine/requests.py:223`, `endpoint/src/endpoint/operations/arguments.py:118`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

A named API: Drupal's JSON:API needs `application/vnd.api+json` for ordinary bodies and `application/octet-stream` for a file upload (its page "File Uploads"). A client with the first in `HEADERS` sends the upload under the wrong type, whatever `media_type` says. The minecraft example itself sets no `Content-Type` in `HEADERS`, so it does not meet this.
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

**First proposal:**

In `build_call`, replace `merged = merge_headers(typed, runtime.headers)`:

      client = runtime.headers
      if files is not None:
          # The transport writes it, with the boundary the body needs.
          client = merge_headers(client, {"Content-Type": None})
      elif media != JSON_MEDIA:
          client = merge_headers(client, typed)
      merged = merge_headers(typed, client)

  Tried alone: 1603 passed, ruff and mypy clean. The two calls then send `application/x-www-form-urlencoded` and `multipart/form-data; boundary=...`.

**Trade-offs and behavior changes:**

A client `Content-Type` still applies to JSON bodies and to requests without a body. It no longer applies to a body with a non-default media type (`application/merge-patch+json`, `text/plain`, raw bytes with `image/png`), or to multipart, including an all-`None` one. An operation's or a call's own header still wins. Because `Body()` defaults to JSON, a declared `media_type="application/json"` is still replaced, as today. Timing did not change beyond noise.

### Test

The script above, asserting each header starts with the declared media type.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14; medium holds, with a named API; the fix can be simpler

## engine.requests-04: No test shows that another origin gets no default query or client credential

- Severity: medium
- Type: test
- Where: `endpoint/src/endpoint/engine/requests.py:188`, `endpoint/src/endpoint/engine/requests.py:191`. `direct_call`, lines 188 and 191
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Two one-line changes leak a secret to a foreign host and the suite still passes. With `defaults = True`, the client's `params` (an API key in the query) go along. Without `without_credentials()`, a client `Authorization` header goes along.

### Evidence

Mutations 18 and 19 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 18 | 188 | `defaults  = is_own,` to `defaults  = True,` | full `tests` | survived | engine.requests-04 |
| 19 | 189 | `errors    = errors, /     ) /     return call if is_own else call.without_credentials()` to `errors    = errors, /     ) /     return call` | full `tests` | survived | engine.requests-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/requests.py:187-192`:

```python
        is_stream = is_stream(response),
        defaults  = is_own,
        errors    = errors,
    )
    return call if is_own else call.without_credentials()

```

### Context

- **Callers:** `direct_call` is used at `endpoint/src/endpoint/clients/base.py:299`, `endpoint/src/endpoint/components/base.py:234`. Found by searching for the name.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None: a test only. It passes on the unchanged source on 3.12 and 3.14.

### Test

def test_another_origin_gets_no_default_query_or_client_credential():
          t = MockTransport([Route.json("GET", "/y", {})])
          api = Client(host="https://a.test", transport=t, params={"api_key": "secret"},
                       headers={"Authorization": "secret"})
          api.request("GET", "https://b.test/y", dict)
          assert t.last.query == ()
          assert "Authorization" not in t.last.headers

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- both mutants pass the full suite on 3.14, and the test fails on both. `docs/guides/authentication.md` promises it for credentials and the docstring of `direct_call` for the query, and a call to an upload URL that an API returns, as with Slack's `files.getUploadURLExternal`, depends on it

## engine.requests-05: No test follows a relative link under a host with a path, or a bad link with a password

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/requests.py:217`, `endpoint/src/endpoint/engine/requests.py:220`. `follow_call`, lines 217 and 220
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`follow("x")` on host `https://a.test/api` could drop `/api`, and the error for a bad link could print its password, with the suite still passing.

### Evidence

Mutations 21 and 23 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 21 | 217 | `urljoin(f"{runtime.base_url}/", url)` to `urljoin(runtime.base_url, url)` | full `tests` | survived | engine.requests-05 |
| 23 | 220 | `{hide_credentials(url)} is not` to `{url} is not` | full `tests` | survived | engine.requests-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/requests.py:216-221`:

```python
        try:
            url = urljoin(f"{runtime.base_url}/", url)
        except ValueError:
            raise RequestValidationError(
                f"{hide_credentials(url)} is not a valid URL",
            ) from None
```

### Context

- **Callers:** `follow_call` is used at `endpoint/src/endpoint/clients/async_client.py:163`, `endpoint/src/endpoint/clients/client.py:186`. Found by searching for the name.
- **Related findings:** engine.bodies-03.

### Fix

Add the tests. No source change.

**Trade-offs and behavior changes:**

None: tests only. Both pass on the unchanged source on 3.12 and 3.14.

### Test

With `client` as in engine.bodies-03:

      def test_a_relative_link_stays_under_the_hosts_path():
          api, t = client(Route.json("GET", "/api/x", {}))
          api.follow("x", dict)
          assert t.last.path == "/api/x"

      def test_a_bad_link_is_reported_without_its_password():
          api, _ = client()
          with pytest.raises(RequestValidationError) as caught:
              api.follow("//user:hunter2@[", dict)
          assert "hunter2" not in str(caught.value)

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant

## Considered

- `headers={}` as a default argument. It is only read: `merge_headers` builds a new dict.
- A client header such as `X-RapidAPI-Key` is sent to another origin. `docs/guides/authentication.md` says only four header names are stripped from hand-set headers.
- `follow_call` resolves a relative URL by RFC 3986, so `/items` drops the host's path prefix while `request("GET", "/items")` keeps it. A link a server sends already holds its own prefix.
- `follow_call` adds no client query defaults, so a signed link stays intact. The docstring says so.
- A client default named `ids` is not replaced by a bracket-style `ids[]` pair. No client or example declares both.

Every mutation tried is in `../original/modules/engine.requests.md`.

## Minor

- none

## Unproven

- none
