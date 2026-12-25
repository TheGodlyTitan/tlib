---
id: CONTRACT-0051
title: "A walk that follows a link drops `options.params`, and the guide says it keeps them"
type: contract
severity: low
status: fixed
where: "src/endpoint/operations/pages.py:32-71"
symbol: "url_call"
files:
  - "src/endpoint/operations/pages.py"
  - "docs/guides/pagination.md"
  - "tests/test_binding.py"
depends: []
after: []
known_as:
  - "HUNT-001/operations.pages-01"
question: ""
answer: ""
note: ""
commits:
  - "c6782021b2d6101e4c44f60fa96f06c6120e900a"
duplicate_of: ""
---

## Problem

Entry messages.options-E2 (this fault), confirmed. `url_call` sets `params=()`, so `RequestOptions(params=...)` reaches the first page only. The guide says later pages keep the call's `RequestOptions`. Dropping them is right, because a link is sent as given. The words are wrong.

## Evidence

`next_page=lambda page, sent: page["next"]`, `options=RequestOptions(params={"lang": "en"})`:

      https://api.test/things           (('lang', 'en'),)
      https://api.test/things?cursor=2  (('cursor', '2'),)

## Cause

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

## Context

- **Callers:** `url_call` is used at `endpoint/src/endpoint/operations/base.py:348`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.options-E2, below.

**messages.options-E2, seen from `messages.options`: A walk that follows a link drops `options.params`, while the guide says it keeps them**

`next_call` sets `params=()` for a link, so `RequestOptions(params=...)` applies to the first page only. `docs/guides/pagination.md` ("What every page shares") says later pages keep the call's `RequestOptions`. Dropping them looks intended, because a link is sent as given, and the `next_call` docstring does not list params as kept. So the guide is what is wrong.

Verdict: confirmed -- covered by operations.pages-01

A listing with `next_page=lambda page, sent: page.next`, first page `next` = `https://api.test/things?cursor=2`, walked with `options=RequestOptions(params={"lang": "en"})`:

      https://api.test/things           (('lang', 'en'),)
      https://api.test/things?cursor=2  (('cursor', '2'),)

Legacy HUNT-001/operations.pages-01 · local/endpoint/hunts/001/findings.md:328 · local/endpoint/hunts/001/modules/operations.pages.md:6

`endpoint/src/endpoint/operations/pages.py:32-71`. `url_call`, lines 32-71, and `docs/guides/pagination.md` "What every page shares"

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/operations.pages.md:5, trace.md:247. Raised low, verdict confirmed, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits c678202.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.paged_call-01 before -02. operations.pages-01 and -E1 edit the same docstring and guide.

**First proposal:**

In the guide: "Later pages raise the operation's own errors, and keep the call's headers and `RequestOptions`. A page named by a URL is sent as written, so query parameters, `options.params` included, are not added to it." In `url_call`, add to the docstring: "Query parameters are not kept: the URL is sent as given."

**Trade-offs and behavior changes:**

None. Words only.

## Test

None needed for words. `test_a_next_url_is_resolved_and_keeps_the_calls_settings` could also pass `params=` and assert it is absent.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

## Verified

confirmed -- page 2 is sent without `params` on 3.12 and 3.14 while the guide says options are kept; covers messages.options-E2 (this fault)
