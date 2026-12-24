# operations.pages
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 0 revised, 0 rejected

## operations.pages-01: A walk that follows a link drops `options.params`, and the guide says it keeps them
- Verdict:   confirmed -- page 2 is sent without `params` on 3.12 and 3.14 while the guide says options are kept; covers messages.options-E2
- Final severity: low
- Where:     `url_call`, lines 32-71, and `docs/guides/pagination.md` "What every page shares"
- Type:      contract
- Severity:  low
- Problem:   Entry messages.options-E2, confirmed. `url_call` sets `params=()`, so `RequestOptions(params=...)` reaches the first page only. The guide says later pages keep the call's `RequestOptions`. Dropping them is right, because a link is sent as given. The words are wrong.
- Evidence:  `next_page=lambda page, sent: page["next"]`, `options=RequestOptions(params={"lang": "en"})`:

        https://api.test/things           (('lang', 'en'),)
        https://api.test/things?cursor=2  (('cursor', '2'),)

- Fix:       In the guide: "Later pages raise the operation's own errors, and keep the call's headers and `RequestOptions`. A page named by a URL is sent as written, so query parameters, `options.params` included, are not added to it." In `url_call`, add to the docstring: "Query parameters are not kept: the URL is sent as given."
- Trade-off: None. Words only.
- Test:      None needed for words. `test_a_next_url_is_resolved_and_keeps_the_calls_settings` could also pass `params=` and assert it is absent.

## operations.pages-02: An `items` property that fails is reported as missing, and its error is lost
- Verdict:   confirmed -- `__cause__` and `__context__` are None on 3.12 and 3.14; with the fix the cause names the missing attribute; suite, ruff, mypy pass
- Final severity: low
- Where:     `page_items`, lines 108-115
- Type:      bug
- Severity:  low
- Problem:   `getattr(page, "items", ...)` swallows an `AttributeError` raised inside the property. The SDK author is told to add a property that already exists, and the real fault (a misspelt field) is in neither `__cause__` nor `__context__`.
- Evidence:  Same on 3.12 and 3.14:

        class Bad:
            @property
            def items(self):
                return self.dta
        page_items(Bad())
        # DefinitionError: Bad does not say where its items are; add a property named `items` ...
        # __cause__ None, __context__ None

- Fix:

        cause: AttributeError | None = None
        try:
            found = page.items
        except AttributeError as exc:
            found, cause = None, exc
        if cause is not None or callable(found):
            raise DefinitionError(...) from cause

- Trade-off: The message and class are the same. A page with no `items` now also carries the plain `AttributeError` as its cause. Compared on a plain object, a method, `None`, a `__getattr__` object, `dict`, `str`, `list` and `int`: same result or error for each. The suite, mypy, pyright and ruff pass (2036 passed, 1 skipped). It runs once per page.
- Test:      `page_items(Bad())` raises `DefinitionError` whose `__cause__` mentions `dta`.

## operations.pages-03: Most rules for telling pages apart, and for what a link GET carries, are untested
- Verdict:   confirmed -- all ten mutations pass `tests` and each fails the proposed file, which passes unchanged (9 passed)
- Final severity: low
- Where:     `url_call`, `page_token`, `renew_key`, lines 32-147
- Type:      test
- Severity:  low
- Problem:   Ten changes to these functions pass the whole suite. Some would hurt users: without headers or the method in the token, a walk whose cursor travels in a header, or a `POST` answered by a link to the same URL, is refused as "already visited"; without `files=None`, a link `GET` sends the upload again to whatever host the response names.
- Evidence:  The rows marked operations.pages-03 below, each run against the full suite.
- Fix:       A new file, `tests/test_page_identity.py`:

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

- Trade-off: It calls three functions that are not exported, so a signature change touches the test. The file passes on the unchanged source (9 passed) and ruff passes.
- Test:      Each of the ten changes fails it (run one at a time).

## Elsewhere
### operations.pages-E1: A relative next link is resolved against the first page, not the page that gave it
- Verdict:   confirmed -- page 3 is asked at /n/p3 on 3.12 and 3.14; no finding covers it; with the fix it is /v2/items/p3, suite, ruff, mypy pass
- Final severity: low
- Correction: Three parts. In `page_calls`: `call = first` after the first `yield`, and inside the `try` `call = url_call(first, urljoin(call.request.url, following), header)` (import `urljoin`). `url_call` still compares origins with the first page. The docstring of `url_call` and docs/guides/pagination.md ("relative to the first page's") become "relative to the page that gave it".
- Decision: Change the documented rule so that a relative next link is resolved against the page that gave it (RFC 3986 5.1.3, as `Response.links` does)?
- Module:    operations.base (`page_calls`, line 348; `url_call` in operations.pages then needs its docstring changed, as does the guide)
- Severity:  low
- Problem:   `url_call(first, following, header)` joins `following` to the first page's URL. If page 1 links to another path or host and page 2 answers with a relative link, the walk asks the wrong address, with the caller's credentials when that is the client's own origin. RFC 3986 5.1.3 takes the URL used to fetch the document as the base, and `Response.links` already does so. The docstring and guide say "relative to the first page's", with no reason given.
- Evidence:  Listing at `/n/items`, `next_page=lambda page, sent: page["next"]`. Page 1 gives `/v2/items/p2`, page 2 gives `p3`:

        requested: /n/items, /v2/items/p2, /n/p3
        expected:  /n/items, /v2/items/p2, /v2/items/p3

    Tested fix, in `page_calls`: set `call = first` before the loop, and pass `urljoin(call.request.url, following)` to `url_call` inside the `try`. It gives `/v2/items/p3`; the suite passes (2036 passed, 1 skipped). Credentials are still compared with the first page.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 63 | link keeps first page's params | `pytest -x` (full) | caught (pytest) | - |
| 2 | 61 | link keeps the method | `pytest -x` (full) | caught (pytest) | - |
| 3 | 64 | link keeps Content-Type | `pytest -x` (full) | caught (pytest) | - |
| 4 | 64 | link keeps key header | `pytest -x` (full) | caught (pytest) | - |
| 5 | 65 | link keeps body | `pytest -x` (full) | caught (pytest) | - |
| 6 | 66 | link keeps files | `pytest -x` (full) | survived | operations.pages-03 |
| 7 | 67 | link keeps idempotency_key | `pytest -x` (full) | survived | operations.pages-03 |
| 8 | 69 | credentials follow to another origin | `pytest -x` (full) | caught (pytest) | - |
| 9 | 81 | token ignores params | `pytest -x` (full) | caught (pytest) | - |
| 10 | 85 | token keeps query order | `pytest -x` (full) | survived | operations.pages-03 |
| 11 | 84 | token keeps fragment | `pytest -x` (full) | survived | operations.pages-03 |
| 12 | 86 | token ignores headers | `pytest -x` (full) | survived | operations.pages-03 |
| 13 | 86 | token keeps key header | `pytest -x` (full) | caught (pytest) | - |
| 14 | 87 | token ignores body | `pytest -x` (full) | caught (pytest) | - |
| 15 | 88 | token ignores files | `pytest -x` (full) | survived | operations.pages-03 |
| 16 | 83 | token ignores method | `pytest -x` (full) | survived | operations.pages-03 |
| 17 | 81 | token drops blank values | `pytest -x` (full) | survived | operations.pages-03 |
| 18 | 104 | Result not opened | `pytest -x` (full) | caught (pytest) | - |
| 19 | 109 | items method accepted | `pytest -x` (full) | caught (pytest) | - |
| 20 | 115 | null items returned as None | `pytest -x` (full) | caught (pytest) | - |
| 21 | 107 | None page returned as None | `pytest -x` (full) | caught (pytest) | - |
| 22 | 120 | headers_without case sensitive | `pytest -x` (full) | caught (pytest) | - |
| 23 | 136 | renew replaces a changed key | `pytest -x` (full) | survived | operations.pages-03 |
| 24 | 140 | idempotent method given new key | `pytest -x` (full) | survived | operations.pages-03 |
| 25 | 140 | unsafe method given no key | `pytest -x` (full) | caught (pytest) | - |
| 26 | 142 | new key not sent in header | `pytest -x` (full) | caught (pytest) | - |

## Considered and kept
- `url_call` compares origins with the first page's URL, not the previous one: credentials follow only to where the caller first sent them.
- `page_token` keeps the order of repeated values of one name (stable sort by name), since that order can matter.
- `page_token` does not lower-case the host or drop a default port. A link that differs only so is fetched once more and then refused.
- `renew_key` asks `is_idempotent`, which looks at the method only, so a `GET` with a caller's key drops it on later pages and a `POST` gets a new one. That is what the docstring says.
- `repr(request.files)` in the token: multipart bodies are bytes in memory, so `repr` is stable. It builds a string per page, small next to sending the body.
- `NextPage` types `page` as `Any`: the guide says a lambda's `page` is not checked.

## Unproven
None.
