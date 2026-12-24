# Module: operations.pages

- Stage: verified
- File: endpoint/src/endpoint/operations/pages.py

## operations.pages-01: A walk that follows a link drops `options.params`, and the guide says it keeps them

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/operations/pages.py:32-71`. `url_call`, lines 32-71, and `docs/guides/pagination.md` "What every page shares"
- Files: `endpoint/src/endpoint/operations/pages.py`, `endpoint/docs/guides/pagination.md`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Entry messages.options-E2 (this fault), confirmed. `url_call` sets `params=()`, so `RequestOptions(params=...)` reaches the first page only. The guide says later pages keep the call's `RequestOptions`. Dropping them is right, because a link is sent as given. The words are wrong.

### Evidence

`next_page=lambda page, sent: page["next"]`, `options=RequestOptions(params={"lang": "en"})`:

      https://api.test/things           (('lang', 'en'),)
      https://api.test/things?cursor=2  (('cursor', '2'),)

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/pages.py:31-72`:

```python
    [Any, Mapping[str, Any]],
    Mapping[str, object] | str | None,
]
"""Reads what follows one page, given the arguments that fetched it."""


def url_call(first: Call, url: str, key_header: str | None) -> Call:
    """Return the GET for a next page an API named by its URL.

    It keeps what the caller set on `first`: headers, timeout, deadline
    and signing. Credentials are removed where the URL is on another
    origin, because a response body is data and may name any host.

    Parameters
    ----------
    url
        An absolute URL, or one relative to the first page's.
    key_header
        The header carrying an idempotency key, which belongs to the
        first page alone.

    Raises
    ------
    `ValueError`
        If `url` is not a URL.
    """
    request = first.request
    target  = urljoin(request.url, url)
    call    = replace(first, request=replace(
        request,
        method          = str(OpMethod.GET),
        url             = target,
        params          = (),
        headers         = headers_without(request, "Content-Type", key_header),
        content         = None,
        files           = None,
        idempotency_key = None,
    ))
    if same_origin(request.url, target):
        return call
    return call.without_credentials()

```

### Context

- **Callers:** `url_call` is used at `endpoint/src/endpoint/operations/base.py:348`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.options-E2, below.

**messages.options-E2, seen from `messages.options`: A walk that follows a link drops `options.params`, while the guide says it keeps them**

`next_call` sets `params=()` for a link, so `RequestOptions(params=...)` applies to the first page only. `docs/guides/pagination.md` ("What every page shares") says later pages keep the call's `RequestOptions`. Dropping them looks intended, because a link is sent as given, and the `next_call` docstring does not list params as kept. So the guide is what is wrong.

Verdict: confirmed -- covered by operations.pages-01

A listing with `next_page=lambda page, sent: page.next`, first page `next` = `https://api.test/things?cursor=2`, walked with `options=RequestOptions(params={"lang": "en"})`:

      https://api.test/things           (('lang', 'en'),)
      https://api.test/things?cursor=2  (('cursor', '2'),)

### Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.paged_call-01 before -02. operations.pages-01 and -E1 edit the same docstring and guide.

**First proposal:**

In the guide: "Later pages raise the operation's own errors, and keep the call's headers and `RequestOptions`. A page named by a URL is sent as written, so query parameters, `options.params` included, are not added to it." In `url_call`, add to the docstring: "Query parameters are not kept: the URL is sent as given."

**Trade-offs and behavior changes:**

None. Words only.

### Test

None needed for words. `test_a_next_url_is_resolved_and_keeps_the_calls_settings` could also pass `params=` and assert it is absent.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- page 2 is sent without `params` on 3.12 and 3.14 while the guide says options are kept; covers messages.options-E2 (this fault)

## operations.pages-02: An `items` property that fails is reported as missing, and its error is lost

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/pages.py:108-115`. `page_items`, lines 108-115
- Files: `endpoint/src/endpoint/operations/pages.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`getattr(page, "items", ...)` swallows an `AttributeError` raised inside the property. The SDK author is told to add a property that already exists, and the real fault (a misspelt field) is in neither `__cause__` nor `__context__`.

### Evidence

Same on 3.12 and 3.14:

      class Bad:
          @property
          def items(self):
              return self.dta
      page_items(Bad())
      # DefinitionError: Bad does not say where its items are; add a property named `items` ...
      # __cause__ None, __context__ None

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/pages.py:107-116`:

```python
        return page or ()
    found = getattr(page, "items", ...)
    if found is ... or callable(found):
        raise DefinitionError(
            f"{type(page).__name__} does not say where its items are; "
            f"add a property named `items` that returns them, or read "
            f".pages()",
        )
    return found or ()

```

### Context

- **Callers:** `page_items` is used at `endpoint/src/endpoint/operations/awaited.py:79`, `endpoint/src/endpoint/operations/blocking.py:79`. Found by searching for the name.

### Fix

cause: AttributeError | None = None
      try:
          found = page.items
      except AttributeError as exc:
          found, cause = None, exc
      if cause is not None or callable(found):
          raise DefinitionError(...) from cause

**Trade-offs and behavior changes:**

The message and class are the same. A page with no `items` now also carries the plain `AttributeError` as its cause. Compared on a plain object, a method, `None`, a `__getattr__` object, `dict`, `str`, `list` and `int`: same result or error for each. The suite, mypy, pyright and ruff pass (2036 passed, 1 skipped). It runs once per page.

### Test

`page_items(Bad())` raises `DefinitionError` whose `__cause__` mentions `dta`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- `__cause__` and `__context__` are None on 3.12 and 3.14; with the fix the cause names the missing attribute; suite, ruff, mypy pass

## operations.pages-03: Most rules for telling pages apart, and for what a link GET carries, are untested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/pages.py:32-147`. `url_call`, `page_token`, `renew_key`, lines 32-147
- Files: `endpoint/tests/test_page_identity.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Ten changes to these functions pass the whole suite. Some would hurt users: without headers or the method in the token, a walk whose cursor travels in a header, or a `POST` answered by a link to the same URL, is refused as "already visited"; without `files=None`, a link `GET` sends the upload again to whatever host the response names.

### Evidence

The rows marked operations.pages-03 below, each run against the full suite.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 6 | 66 | link keeps files | `pytest -x` (full) | survived | operations.pages-03 |
| 7 | 67 | link keeps idempotency_key | `pytest -x` (full) | survived | operations.pages-03 |
| 10 | 85 | token keeps query order | `pytest -x` (full) | survived | operations.pages-03 |
| 11 | 84 | token keeps fragment | `pytest -x` (full) | survived | operations.pages-03 |
| 12 | 86 | token ignores headers | `pytest -x` (full) | survived | operations.pages-03 |
| 15 | 88 | token ignores files | `pytest -x` (full) | survived | operations.pages-03 |
| 16 | 83 | token ignores method | `pytest -x` (full) | survived | operations.pages-03 |
| 17 | 81 | token drops blank values | `pytest -x` (full) | survived | operations.pages-03 |
| 23 | 136 | renew replaces a changed key | `pytest -x` (full) | survived | operations.pages-03 |
| 24 | 140 | idempotent method given new key | `pytest -x` (full) | survived | operations.pages-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/pages.py:31-80`:

```python
    [Any, Mapping[str, Any]],
    Mapping[str, object] | str | None,
]
"""Reads what follows one page, given the arguments that fetched it."""


def url_call(first: Call, url: str, key_header: str | None) -> Call:
    """Return the GET for a next page an API named by its URL.

    It keeps what the caller set on `first`: headers, timeout, deadline
    and signing. Credentials are removed where the URL is on another
    origin, because a response body is data and may name any host.

    Parameters
    ----------
    url
        An absolute URL, or one relative to the first page's.
    key_header
        The header carrying an idempotency key, which belongs to the
        first page alone.

    Raises
    ------
    `ValueError`
        If `url` is not a URL.
    """
    request = first.request
    target  = urljoin(request.url, url)
    call    = replace(first, request=replace(
        request,
        method          = str(OpMethod.GET),
        url             = target,
        params          = (),
        headers         = headers_without(request, "Content-Type", key_header),
        content         = None,
        files           = None,
        idempotency_key = None,
    ))
    if same_origin(request.url, target):
        return call
    return call.without_credentials()


def page_token(request: Request, key_header: str | None) -> Hashable:
    """Return what tells one page's request from another's.

    An idempotency key is left out, since each call may generate one. A
    query reads the same inside the URL as beside it, and in any order.
    """
    split = urlsplit(request.url)
```

### Context

- **Callers:** `url_call` is used at `endpoint/src/endpoint/operations/base.py:348`; `page_token` is used at `endpoint/src/endpoint/operations/base.py:340`, `endpoint/src/endpoint/operations/base.py:358`. Found by searching for the name.

### Fix

A new file, `tests/test_page_identity.py`:

      """Covers what tells one page from another, and the key a later page gets."""
      import pytest

      from endpoint.engine import Call
      from endpoint.messages import Request
      from endpoint.operations.pages import page_token, renew_key, url_call

      FIRST = "https://api.test/x?a=1&b=2"


      def token(url=FIRST, method="GET", **fields):
          return page_token(Request(method, url, **fields), None)


      @pytest.mark.parametrize("url", [
          "https://api.test/x?b=2&a=1", "https://api.test/x?a=1&b=2#part",
      ])
      def test_the_same_page_written_another_way(url):
          assert token(url) == token()


      @pytest.mark.parametrize("other", [
          {"url": FIRST + "&c="},
          {"method": "POST"},
          {"headers": {"X-Cursor": "2"}},
          {"files": {"f": b"2"}},
      ])
      def test_a_page_that_differs(other):
          assert token(**other) != token()


      def keyed(method, key):
          request = Request(method, FIRST, idempotency_key=key)
          return Call(request=request, accepts=None)


      def test_a_key_a_later_page_chose_is_kept():
          later = keyed("POST", "mine")
          assert renew_key(later, keyed("POST", "first"), "Key") is later


      def test_a_method_safe_to_repeat_gets_no_new_key():
          later = renew_key(keyed("GET", "k"), keyed("GET", "k"), "Key")
          assert later.request.idempotency_key is None
          assert "Key" not in later.request.headers


      def test_a_link_is_asked_for_with_nothing_to_send():
          request = Request("POST", FIRST, files={"f": b"1"}, idempotency_key="k")
          sent    = url_call(Call(request=request, accepts=None), "/next", None).request
          assert (sent.files, sent.idempotency_key) == (None, None)

**Trade-offs and behavior changes:**

It calls three functions that are not exported, so a signature change touches the test. The file passes on the unchanged source (9 passed) and ruff passes.

### Test

Each of the ten changes fails it (run one at a time).

### Verified

confirmed -- all ten mutations pass `tests` and each fails the proposed file, which passes unchanged (9 passed)

## Considered

- `url_call` compares origins with the first page's URL, not the previous one: credentials follow only to where the caller first sent them.
- `page_token` keeps the order of repeated values of one name (stable sort by name), since that order can matter.
- `page_token` does not lower-case the host or drop a default port. A link that differs only so is fetched once more and then refused.
- `renew_key` asks `is_idempotent`, which looks at the method only, so a `GET` with a caller's key drops it on later pages and a `POST` gets a new one. That is what the docstring says.
- `repr(request.files)` in the token: multipart bodies are bytes in memory, so `repr` is stable. It builds a string per page, small next to sending the body.
- `NextPage` types `page` as `Any`: the guide says a lambda's `page` is not checked.

Every mutation tried is in `../original/modules/operations.pages.md`.

## Minor

- none

## Unproven

- none
