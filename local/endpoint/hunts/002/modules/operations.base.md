# Module: operations.base

- Stage: verified
- File: endpoint/src/endpoint/operations/base.py

## operations.base-01: After a redirect, a relative next link asks for the wrong address

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:372-376`, `page_calls`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/src/endpoint/engine/call.py`, `endpoint/src/endpoint/engine/hops.py`, `endpoint/src/endpoint/operations/pages.py`, `endpoint/docs/guides/pagination.md`, `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: Today a relative next link resolves against the URL requested for the page, even after a redirect (a documented limit). Resolve it against the URL that answered instead? After a redirect to another host, later pages then go to that host, without credentials but with the client's other headers, as the redirect itself did. Recommended: Yes, RFC 3986 5.1.3 says so and `Response.links` already does it.
- Note: none
- Verdict: confirmed

### Problem

Known as U-47, a documented limit. A page is redirected and its body gives a relative next link. The walk resolves it against the address it asked for, not the one that answered.

- **Actual:** `/v2/items` redirects to `/moved/deep/p1`, which links to `p3`: the walk asks `/v2/p3`, with credentials. After a redirect to another host it asks the client's own host.
- **Expected:** `/moved/deep/p3`, as `page.response.links` gives for the same link in a `Link` header. The pagination guide, lines 97-98, documents today's behavior.
- **Who meets it:** A client with `MAX_REDIRECTS` set, an API that redirects a listing and writes relative links in the body. Unusual; silent where the wrong address answers.

### Evidence

```python
from endpoint import BearerAuth, Client, Resource, Response, Result, mount, operation
from endpoint.testing import MockTransport

class Items(Resource[dict]):
    @operation.get("/items", next_page=lambda page, sent: page.value.get("next"))
    def list(self) -> Result[dict]: ...

class Api(Client):
    HOST          = "https://a.test"
    MAX_REDIRECTS = 3
    @mount(path="/v2")
    def v2(self) -> Items: ...

def server(to):
    def answer(r):
        if r.url.endswith("/v2/items"):
            return Response(302, {"Location": to}, b"", r)
        body = b'{"next": "p3"}' if r.url.endswith("p1") else b"{}"
        return Response(200, {"Content-Type": "application/json"}, body, r)
    return answer

for to in ("/moved/deep/p1", "https://cdn.test/moved/deep/p1"):
    t = MockTransport(fallback=server(to))
    list(Api(transport=t, auth=BearerAuth("S")).v2.list.pages())
    print([(c.url[8:], "auth" if "authorization" in {k.lower() for k in c.headers} else "no-auth") for c in t.calls])
```

```text
[('a.test/v2/items', 'auth'), ('a.test/moved/deep/p1', 'auth'), ('a.test/v2/p3', 'auth')]
[('a.test/v2/items', 'auth'), ('cdn.test/moved/deep/p1', 'no-auth'), ('a.test/v2/p3', 'auth')]
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

`page_calls` joins the link to `call.request.url` (`base.py:375`), the request before any redirect. `follow_hops` follows redirects on a local copy (`engine/hops.py:91`), and only the decoded page comes back. `Call.sent` holds the last request, but signed: an `Auth` may rewrite its URL, so it is not the base to resolve against.

### Context

- **Callers:** `page_calls` only, for `.pages` and `.items` of both callers. `Call.sent` is otherwise used by `exchange`.
- **Same fault elsewhere:** Blocking and async alike. A `Link` header read through `page.response.links` is already right.
- **Must keep working:** `url_call` must still compare origins with the first page's URL (`pages.py`), so a link on a foreign host stays without credentials. `test_a_relative_next_link_is_resolved_against_the_page_that_gave_it`. A mapping from `next_page` is not affected.
- **Useful:** `Call.sent` (`engine/call.py:58`), "the request as it was last sent, signed and after any redirect".

### Fix

Let `follow_hops` also leave the URL it last requested, before signing, in a new `Call.reached`, and join against that. Describe it in the `Call` docstring. In the guide and the `url_call` docstring, say a link resolves against the URL that answered.

```python
# engine/call.py
reached: list[str] | None = field(default=None, repr=False, compare=False)

# engine/hops.py, before the request is signed
if call.reached is not None:
    call.reached[:] = (request.url,)

# base.py, page_calls; `replace` needs importing from dataclasses
call = replace(first, reached=[])
page = yield plan, runtime, call
...
assert call.reached
target = urljoin(call.reached[0], following)
call   = url_call(first, target, header)
...
call = replace(call, reached=[])
page = yield plan, runtime, call
```

- **Tried:** Yes, 3.12 and 3.14, both modes: redirected, off-origin, https to http, a redirected second page, cached and revalidated walks, and `ApiKeyAuth` in the query. Without a redirect the address is today's, also under an auth that rewrites the URL. Same results with engine.exchange-01, -02 and messages.options-01 applied; the suite then fails only the test engine.exchange-02 replaces.
- **Behavior changes:** Relative links after a redirect resolve elsewhere. After an off-origin redirect the next pages go to that origin, unsigned and without credential headers or the query key, where today they go to the client's host with them. A header of the client's own, such as `X-Api-Token`, goes with them, as it already went with the redirect.
- **Trade-offs:** An API that redirects off origin and means its relative links for the first host would now get no credentials there, and could return the old URL from `next_page` as a complete one.
- **Rejected:** Joining against `Call.sent`, the first version of this fix: with no redirect, an auth that moves the request to a regional host lost its credentials on page 2, and one that adds a path prefix sent `/t1/t1/v2/p2`; it also changed `exchange`. Using `page.response.url`: it is signed too, and `page_calls` has only the decoded model.

### Test

In `endpoint/tests/test_binding.py`, beside `test_a_relative_next_link_is_resolved_against_the_page_that_gave_it`, both modes: a redirected page with a relative link asks under the target, once with `cache=MemoryCache()`; off origin sends no `Authorization`; an auth that rewrites the host keeps its credentials on page 2.

### Verified

Ran the script on 3.12 and 3.14. **Replaced the fix**, which broke walks with no redirect under a URL-rewriting auth and did not import `replace`. It no longer touches `engine/exchange.py`, so it shares no file with engine.exchange-02. Files and Question follow.

## operations.base-02: A relative next link that points at itself is followed for 1,000 requests

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/operations/base.py:371-376`, `page_calls`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_pages.py`
- Depends: none
- After: none
- Question: Today a relative next link that points at itself (`items/p2` from `/items/`) is followed one level deeper each time, 1,000 requests and pages by default, then `PaginationError`. Choose: (A) accept it, at the cost of those requests and repeated items, lowered per operation by `page_limit=`; (B) stop when the same link text gives a new address, which still runs to 1,000 for links from `page.response.links` and refuses an API that walks `older/`, `older/` on purpose. Recommended: A, it is what RFC 3986 says, it is bounded, and it needs a broken server that answers at every depth.
- Note: none
- Verdict: confirmed

### Problem

Known as U-48, the owner's decision. A server sends `items/p2` from `/items/`, meaning the root. It resolves one level deeper each time, so no address repeats and the guard does not stop it.

- **Actual:** 1,000 requests and 1,000 pages yielded, then `PaginationError`.
- **Expected:** Either that, bounded by `page_limit` as the guide's "Stopping" says, or an earlier stop. Before hunt 001's operations.base-06 such a walk stopped after 2.
- **Who meets it:** A caller of an API with that bug behind a route that answers any depth. `.items()` yields the same items up to 1,000 times before the error.

### Evidence

```python
from endpoint import Client, PaginationError, Resource, Response, Result, mount, operation
from endpoint.testing import MockTransport

class Items(Resource[dict]):
    @operation.get("/", next_page=lambda page, sent: page["next"])
    def body(self) -> dict: ...
    @operation.get("/", next_page=lambda page, sent: page.response.links.get("next"))
    def header(self) -> Result[dict]: ...

class Api(Client):
    HOST = "https://a.test"
    @mount(path="/items")
    def items(self) -> Items: ...

def page(r):
    head = {"Content-Type": "application/json", "Link": '<items/p2>; rel="next"'}
    return Response(200, head, b'{"next": "items/p2"}', r)

for name in ("body", "header"):
    t, got = MockTransport(fallback=page), 0
    try:
        for _ in getattr(Api(transport=t).items, name).pages():
            got += 1
    except PaginationError as error:
        print(name, len(t.calls), "requests,", got, "pages,", error)
    print([c.url[14:] for c in t.calls[:3]])
```

```text
body 1000 requests, 1000 pages, stopped after 1000 page(s): the API is still supplying a next page
['/items', '/items/p2', '/items/items/p2']
header 1000 requests, 1000 pages, stopped after 1000 page(s): the API is still supplying a next page
['/items', '/items/p2', '/items/items/p2']
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

`urljoin` against the previous page's URL gives a new, longer address each time, so `PageGuard.admit` (`pagination/guard.py`) sees no repeat. Only `page_limit` ends it.

### Context

- **Callers:** `page_calls` for `.pages` and `.items`, both modes.
- **Same fault elsewhere:** Async alike. A `Link` header read by `page.response.links` is resolved before `next_page` returns it, and did this before hunt 001 too.
- **Must keep working:** `test_a_repeated_page_is_refused` in `endpoint/tests/test_pages.py` and `test_a_runaway_traversal_is_stopped` in `examples/congress/tests`: a repeated address must still raise the "already visited" message.
- **Useful:** Choices:
  - **A. Accept.** No code. Cost: up to 1,000 wasted requests and duplicate items before the error; `page_limit=` lowers it per operation.
  - **B. Stop when the same link text gives a new address.** Tried: 8 lines, stops after 2 requests, the suite passes. Cost: the `Link` header case still runs to 1,000, since its links arrive resolved; an API whose links are the same relative text each time and deepen or are redirected to a new place on purpose would now be refused.

### Fix

Only for B:

```python
last = None
while page is not None:
    ...
    again = False
    if isinstance(following, str):
        again, last = following == last, following
        ...
    guard.admit(page_token(call.request, header))
    # New, yet named by the same text: it only resolves deeper.
    if again:
        raise PaginationError("stopped: the API repeated its next link")
```

- **Tried:** B in a scratch copy: the body walk stops after 2 requests, blocking and async; the full suite passes on 3.12 (3023 passed) and 3.14 (3031 passed); ruff, mypy and pyright are clean.
- **Behavior changes:** A: none. B: some walks that run today raise.
- **Trade-offs:** B covers only links returned as written in the body.
- **Rejected:** Refusing any link that deepens the path: ordinary nested links do that.

### Test

For B, in `endpoint/tests/test_pages.py`: a page answering `items/p2` at every address raises `PaginationError` after 2 requests, both modes. None for A.

### Verified

Ran the script on 3.12 and 3.14. Tried B: the body walk stops after 2 requests, the header walk still makes 1,000, and a walk of `older/` links that ends properly today is refused; the suite passes on 3.14. **Changed** the question to state that, and shortened B's message, which failed ruff.

## Checked

- Every problem looked at here became a finding or proved wrong.
