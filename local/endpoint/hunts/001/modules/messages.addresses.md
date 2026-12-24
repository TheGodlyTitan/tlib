# Module: messages.addresses

- Stage: verified
- File: endpoint/src/endpoint/messages/addresses.py

## messages.addresses-01: The query of a relative path is read as part of the path

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/messages/addresses.py:48-57`. `fill_address`, lines 48-57
- Files: `endpoint/src/endpoint/messages/addresses.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested.
- Note: none

### Problem

Only a complete URL has its query and fragment set aside. A relative path goes whole into `PathTemplate.parse`. This affects `client.request`, `component.request` and both `url_for` methods. (a) A placeholder in the query is filled with the path encoder, which leaves `&`, `=` and `+` as they are. A value can then add query parameters. (b) Trailing slashes in the query are cut down to one, so data changes without an error. (c) Braces in the query raise `DefinitionError`. The same text on a complete URL is sent as given. (d) `component.request("GET", "?page=2")` sends `/items/?page=2`, not `/items?page=2`. I-016 asked for complete and relative URLs to be treated alike, so that fix is incomplete.

### Evidence

Script (`Api.HOST = "https://api.test"`, `items` is a namespace with `PATH = "/items"`, transport is a `MockTransport`):
```python
api.request("GET", "/search?q={q}", dict, path_params={"q": "a&admin=true"})
api.request("GET", "/search?dir=a//", dict)
api.request("GET", "https://api.test/search?dir=a//", dict)
api.request("GET", '/search?f={"a":1}', dict)
api.items.request("GET", "?page=2", dict)
```
  Output (URL sent, then parsed query):
```
https://api.test/search?q=a&admin=true (('q', 'a'), ('admin', 'true'))
https://api.test/search?dir=a/ (('dir', 'a/'),)
https://api.test/search?dir=a// (('dir', 'a//'),)
DefinitionError path '/search?f={"a":1}' contains a malformed placeholder; ...
https://api.test/items/?page=2 (('page', '2'),)
```
  The docstring (lines 32-33) and `docs/operations.md:260-261` speak of query handling only for a complete URL. A grep of `tests`, `examples` and `docs` found no relative path that relies on a placeholder in its query.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/addresses.py:47-58`:

```python
    """
    if is_complete(path):
        start    = re.search("[?#]", path)
        at       = len(path) if start is None else start.start()
        address  = path[:at]
        names    = PARAM_PATTERN.findall(address)
        template = PathTemplate(address, frozenset(names))
        rest     = path[at:]
    else:
        template = prefix.join(PathTemplate.parse(path))
        rest     = ""

```

### Context

- **Callers:** `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.
- **Related findings:** messages.template-02.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- D3: also refuse a placeholder in the query of a relative `request` or `url_for` path. This part is new: write its test, and check that a complete URL and a followed link holding `{` still work.
- messages.addresses-01 before -02. The new message of messages.template-02 also needs `hide_credentials`.
- messages.addresses-01 and messages.template-02. Chosen: See D3. Why: They treat the same path in two ways.

**The verifier's correction. It wins over the first proposal below:**

Medium rests on the same ground as messages.template-02: a placeholder in a query corrupts ordinary values such as `AT&T`, and GitHub publishes `/search/repositories?q={query}`. After the fix a `request` path keeps `{q}` in its query as literal text, while messages.template-02 makes a declared path refuse it.

**First proposal:**

Split off the query and fragment before the branch, for both kinds.
```python
start   = re.search("[?#]", path)
at      = len(path) if start is None else start.start()
address = path[:at]
if is_complete(address):
    names    = PARAM_PATTERN.findall(address)
    template = PathTemplate(address, frozenset(names))
else:
    template = prefix.join(PathTemplate.parse(address))
...
return template.render({**bound, **values}) + path[at:]
```
  Change the docstring to "Only what comes before the query may hold placeholders". Alone, this passes `tests` (1603 passed, 1 skipped), ruff and mypy.

**Trade-offs and behavior changes:**

A placeholder in the query or fragment of a relative path is no longer filled. Passing `path_params` for it raises "has no placeholder(s)". With no value, or only a bound value, the text `{a}` is now sent as it is (it used to raise or be filled). Query values belong in `params=`. Under a component, `"?x"`, `"/?x"` and `"#f"` now join the component's own path without an added slash. Placeholders, `//` and braces in a query, and these slashes, are the only differences found over 19 odd inputs under two prefixes and the script above. Cost: one `re.search` on relative paths, about 1 us (6.5 to 7.7 us per `fill_address` call, within timing noise). Declared operations do not use `fill_address`.

### Test

```python
url = "/a?q={x}&dir=a//"
assert fill_address(ROOT, url, {}, {}) == url
assert fill_address(PathTemplate.parse("/items"), "?page=2", {}, {}) == "/items?page=2"
```
  Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- all five outputs rerun on 3.12 and 3.14; the fix alone passes the suite and the test catches it

## messages.addresses-02: A malformed placeholder in a complete URL is sent as text

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/addresses.py:52-53`. `fill_address`, lines 52-53
- Files: `endpoint/src/endpoint/messages/addresses.py`, `endpoint/tests/test_messages.py`
- Depends: messages.addresses-01
- Status: open
- Question: none
- Note: none

### Problem

The complete-URL branch builds `PathTemplate` directly, so it skips the checks in `PathTemplate.parse`. `https://api.test/items/{id` and `{item-id}` are sent literally. A relative path raises `DefinitionError`. A repeated `{a}` is filled twice in one and refused in the other. This is the I-053 fix left incomplete for complete URLs.

### Evidence

`fill_address(PathTemplate.parse("/"), path, {}, {"a": 1})`:
```
'https://api.test/{id'     -> https://api.test/{id
'https://api.test/{a-b}'   -> https://api.test/{a-b}
'https://api.test/{a}/{a}' -> https://api.test/1/1
'/items/{id'               -> DefinitionError: ... contains a malformed placeholder
```
  `client.request("GET", "https://api.test/items/{id", dict)` reaches the transport with `/items/{id`. `docs/operations.md:261` says its placeholders are "filled like any other path".

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/addresses.py:51-54`:

```python
        address  = path[:at]
        names    = PARAM_PATTERN.findall(address)
        template = PathTemplate(address, frozenset(names))
        rest     = path[at:]
```

### Context

- **Callers:** `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Apply after messages.addresses-01: both rewrite the same two lines. After 01 they read `names = PathTemplate.parse(address).params` and `template = PathTemplate(address, names)`.

**First proposal:**

Let `parse` check the address. Keep the address itself unchanged.
```python
names    = PathTemplate.parse(address).params
template = PathTemplate(address, names)
```
  Import only `PathTemplate` from `.template`. Alone, this passes `tests` (1603 passed, 1 skipped), ruff and mypy.

**Trade-offs and behavior changes:**

A complete URL with a stray brace, or a repeated placeholder, before its query now raises `DefinitionError`. That includes a brace in the host or password part. Queries and fragments are untouched, and `follow` does not use this function. These are the only differences over the odd inputs. The new message shows the URL, password included, until messages.addresses-E1 (now messages.template-01) is fixed. Cost: one more parse per complete-URL call, a few microseconds (5.6 to 8.4 us, noisy).

### Test

```python
for url in ("https://a.test/{id", "https://a.test/{a-b}", "https://a.test/{a}/{a}"):
    with pytest.raises(DefinitionError):
        fill_address(ROOT, url, {"a": 1}, {})
```
  Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- rerun; the fix alone passes the suite, ruff and mypy

## messages.addresses-03: The unknown-placeholder error shows a URL's password

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/addresses.py:64`. `fill_address`, line 64
- Files: `endpoint/src/endpoint/messages/addresses.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The message prints `template.template` as it is. For a complete URL with user information, the password goes into the exception text, and from there into logs. Other URL errors in the package use `hide_credentials`.

### Evidence

```python
api.request("GET", "https://me:hunter2@api.test/search", dict, path_params={"id": 1})
# RequestValidationError path 'https://me:hunter2@api.test/search' has no placeholder(s) id; it declares: none
```
  `messages/origins.py`, `hide_credentials`, exists for this. `engine/requests.py`, `follow_call`, and `testing/router.py` use it in their messages.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/addresses.py:63-65`:

```python
        raise RequestValidationError(
            f"path {template.template!r} has no placeholder(s) {listed}; it "
            f"declares: {declared}",
```

### Context

- **Callers:** `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.
- **Related findings:** messages.template-01, messages.origins-01, messages.addresses-01.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Shared cause with messages.template-01: an error message prints a path without `hide_credentials`. A malformed URL still shows its password until messages.origins-01 fixes the helper.

**First proposal:**

```python
from .origins import hide_credentials
...
f"path {hide_credentials(template.template)!r} has no "
f"placeholder(s) {listed}; it declares: {declared}",
```
  Alone, this passes `tests` (1603 passed, 1 skipped), ruff and mypy. The "missing a value" message is messages.addresses-E1 (now messages.template-01).

**Trade-offs and behavior changes:**

The message no longer shows user information. For a relative path that holds a query, it also drops the query (not possible after messages.addresses-01). Return values are identical over the odd inputs.

### Test

```python
with pytest.raises(RequestValidationError) as error:
    fill_address(ROOT, "https://me:hunter2@a.test/x", {}, {"id": 1})
assert "hunter2" not in str(error.value)
```
  Fails today, passes with the fix.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- the password is in the message; the fix alone hides it for well-formed URLs

## messages.addresses-04: The docstring leaves out DefinitionError

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/addresses.py:42-46`. `fill_address`, lines 42-46
- Files: `endpoint/src/endpoint/messages/addresses.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

"Raises" lists only `RequestValidationError`. A relative path can also raise `DefinitionError`, from `parse` (malformed or repeated placeholder) and from `join` (same placeholder as the prefix). These are not subclasses of each other, so a caller catching the listed one misses it.

### Evidence

```
'/items/{id'        -> DefinitionError path '/items/{id' contains a malformed placeholder; ...
'/{a}/{a}'          -> DefinitionError path '/{a}/{a}' repeats the placeholder(s) a; ...
'/{a}' under /x/{a} -> DefinitionError cannot mount '/{a}' under '/x/{a}': ...
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/addresses.py:41-47`:

```python

    Raises
    ------
    `RequestValidationError`
        If `values` names no placeholder of the path, or a placeholder has
        no value.
    """
```

### Context

- **Callers:** `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.
- **Related findings:** messages.addresses-02.

### Fix

Add to "Raises":
```
`DefinitionError`
    If the path of a relative URL is malformed, repeats a placeholder,
    or shares one with `prefix`.
```
  After messages.addresses-02, drop "of a relative URL". Alone, this passes `tests`, ruff and mypy.

**Trade-offs and behavior changes:**

None. Docstring only. No code changes.

### Test

`pytest.raises(DefinitionError)` on `fill_address(PathTemplate.parse("/x/{a}"), "/{a}", {}, {})`.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- the three `DefinitionError` cases rerun; the class is not a `RequestValidationError`

## messages.addresses-05: Bound values and the scheme check are not tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/addresses.py:21`, `endpoint/src/endpoint/messages/addresses.py:49`, `endpoint/src/endpoint/messages/addresses.py:67`. `is_complete` line 21; `fill_address` lines 49 and 67
- Files: `endpoint/tests/test_addresses.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The whole `tests` folder still passes when `bound` is never used to fill a path, when `bound` wins over `values`, when unused bound values are refused, when any path starting `http` counts as complete (so `httpbin/get` is not joined), when the scheme check becomes case-sensitive, and when `#` no longer ends the address.

### Evidence

Mutations 1, 3, 4, 10, 11 and 12 below survive: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 21 | `url.lower().startswith` to `url.startswith` | `tests` | survived | messages.addresses-05 |
| 3 | 21 | Schemes to `("http",)` | `tests` | survived | messages.addresses-05 |
| 4 | 49 | `"[?#]"` to `"[?]"` | `tests` | survived | messages.addresses-05 |
| 10 | 59 | Refuse unused `bound` names too | `tests` | survived | messages.addresses-05 |
| 11 | 67 | `{**values, **bound}` | `tests` | survived | messages.addresses-05 |
| 12 | 67 | `values` only, `bound` dropped | `tests` | survived | messages.addresses-05 |
| 15 | 61 | Unknown names left out of the message | `tests` | survived | Message wording only. The type and "no placeholder" are tested |
| 16 | 62 | `or "none"` to `or ""` | `tests` | survived | Message wording only |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/addresses.py:20-22`:

```python
    """Return whether `url` names its own scheme and host."""
    return url.lower().startswith(("http://", "https://"))

```

`endpoint/src/endpoint/messages/addresses.py:48-50`:

```python
    if is_complete(path):
        start    = re.search("[?#]", path)
        at       = len(path) if start is None else start.start()
```

`endpoint/src/endpoint/messages/addresses.py:66-67`:

```python
        )
    return template.render({**bound, **values}) + rest
```

### Context

- **Callers:** `is_complete` is used at `endpoint/src/endpoint/clients/checks.py:40`, `endpoint/src/endpoint/components/base.py:211`, `endpoint/src/endpoint/engine/requests.py:215`, `endpoint/src/endpoint/engine/runtime.py:159`, `endpoint/src/endpoint/messages/addresses.py:48`, `endpoint/src/endpoint/testing/router.py:109`; `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Mutations 15 and 16 also survive; the reason (message wording only) holds.

**First proposal:**

Add `tests/test_addresses.py`:
```python
from endpoint.messages import fill_address, PathTemplate

ROOT = PathTemplate.parse("/")


def test_bound_values_fill_a_path_and_values_win():
    assert fill_address(ROOT, "/{a}", {"a": 1, "unused": 2}, {}) == "/1"
    assert fill_address(ROOT, "/{a}", {"a": 1}, {"a": 2}) == "/2"


def test_only_an_http_scheme_makes_a_url_complete():
    assert fill_address(ROOT, "httpbin/get", {}, {}) == "/httpbin/get"
    assert fill_address(ROOT, "HTTPS://a.test/{a}", {}, {"a": 1}) == "HTTPS://a.test/1"


def test_a_fragment_of_a_complete_url_is_returned_as_given():
    url = "https://a.test/x#{y}"
    assert fill_address(ROOT, url, {}, {}) == url
```
  With these, all six mutations are caught, and the suite gives 1606 passed, 1 skipped.

**Trade-offs and behavior changes:**

None. Tests only; ruff passes on the file.

### Test

The tests above.

### Verified

confirmed -- mutations 1, 3, 4, 10, 11 and 12 rerun: each passes the full `tests` folder and fails with the proposed tests

## Considered

- `is_complete` says "names its own scheme and host" but only checks the prefix, so `https://` passes. The one caller that needs a host, `check_host`, also checks `hostname`. A hostless URL sent on is refused by the transport.
- Only `http` and `https` count as complete. No other scheme can be sent.
- A `None` in `values` hides a bound value and reports it missing. "`values` ... winning over `bound`" covers this.
- A path starting `//` is treated as relative and stays on the client's host.
- Placeholders in the host of a complete URL are filled. Credentials still go only to the client's own origin.
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/messages.addresses.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* A placeholder in the host is encoded with the path rules, which leave `@` and `:` as they are. A value such as `x@other` can change which part of the URL is read as the host. I found no case that reaches a host outside the template's own suffix, and no caller that puts a placeholder in a host. A real client that does so would settle whether a check is needed.
