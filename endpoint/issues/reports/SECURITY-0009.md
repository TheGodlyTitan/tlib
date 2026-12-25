---
id: SECURITY-0009
title: "A long hostile link or redirect takes seconds to be refused"
type: security
severity: medium
status: fixed
where: "src/endpoint/messages/origins.py:35"
symbol: "USER_INFORMATION"
files:
  - "src/endpoint/messages/origins.py"
  - "tests/test_messages.py"
depends: []
after:
  - "SECURITY-0004"
known_as:
  - "HUNT-002/messages.origins-03"
question: ""
answer: ""
note: "Keep the lookahead's end, `[^/?#&=]*(?:[/?#]|$)`, the same as the one after `[^@]*@`; if they differ, the text shown changes or the slowness returns."
commits:
  - "329459bda586a817e1d51f3b0a85dd9025685eeb"
duplicate_of: ""
---

## Problem

An API returns a link, or a redirect, to `http://` and thousands of colons. The call fails as it should, but writing its error takes time that grows with the square of the address's length.

- **Actual:** a 20 KB address holds the CPU for about 3 seconds, with `deadline=1`.
- **Expected:** the call fails at once. `follow_call` says "a response body is data and may name any host it likes".
- **Who meets it:** a client whose API is hostile or taken over, in three places: `client.follow`, as in `examples/nws/client.py`; `.pages()` with a `next_page` that returns a URL, as `next_link` in `examples/congress/pagination.py`; and a redirect, where `MAX_REDIRECTS` is set. In async mode nothing else runs meanwhile. The deadline is silently ignored, so medium, as for messages.text-01. No ordinary server sends it, so not high; nothing is lost and no secret leaves, so not serious.

## Evidence

```python
import time, httpx2
from endpoint import Client, EndpointError
from endpoint.transports import HTTPXTransport

class API(Client):
    MAX_REDIRECTS = 1

def server(request):
    if request.url.path == "/moved":
        return httpx2.Response(302, headers={"Location": link + "@a=b/"})
    if request.url.path == "/items":  # its link to the next page is hostile
        return httpx2.Response(200, json={"next": link})
    raise httpx2.ConnectError("no such host")

def timed(name, call):
    started = time.perf_counter()
    try: call()
    except EndpointError as exc:
        print(f"{size:6} colons, {name}: {time.perf_counter() - started:5.2f} s, {type(exc).__name__}")

for size in (5_000, 10_000, 20_000):
    link = "http://" + ":" * size
    api  = API("https://api.test", transport=HTTPXTransport(transport=httpx2.MockTransport(server)), deadline=1)
    page = api.request("GET", "/items", dict)
    timed("follow  ", lambda: api.follow(page["next"], dict))
    timed("redirect", lambda: api.request("GET", "/moved", dict))
```

```text
  5000 colons, follow  :  0.20 s, RequestValidationError
  5000 colons, redirect:  0.21 s, TransportError
 10000 colons, follow  :  0.80 s, RequestValidationError
 10000 colons, redirect:  0.84 s, TransportError
 20000 colons, follow  :  3.11 s, RequestValidationError
 20000 colons, redirect:  3.83 s, DeadlineExceededError
```

Python 3.14 with httpx2 2.18.1. At 20,000 colons, 3.12 takes 3.09 and 2.91 s, and the oldest dependencies 2.97 and 3.04 s. There the redirect of 10,000 colons also passes the deadline.

## Cause

- The request fails, and its error writes `str(request)`, which calls `hide_credentials`. That runs `USER_INFORMATION` twice, in `match` and in `sub`.
- `USER_INFORMATION` looks for `:` and then `[^@]*@`. With no `@`, or one the next part refuses, it goes back to each earlier colon and reads the rest of the text again.

## Context

- **Callers:** `Request.__str__`, which every transport error and debug log uses, `origin_of`, `follow_call`, `fill_address`, `PathTemplate`, `check_host`, `BaseComponent.__init_subclass__`, `BaseClient.__repr__` and the test router. A server's text reaches the first three. `fill_address` also uses `USER_INFORMATION.match` directly, and needs where it ends
- **Redirects:** `redirect_request` does not follow a port that is not a number, so colons alone are not slow there. With `@a=b/` after them they are a user name and password, and the redirect is followed
- **Same fault elsewhere:** none. `LATE_PASSWORD` in the same file reads the text once and is not slow
- **Must keep working:** every text `hide_credentials` gives today, which the tests in `endpoint/tests/test_messages.py` cover in part
- **Useful:** the first `@` is the same whichever colon the search starts from, so it needs to be found only once

Legacy HUNT-002/messages.origins-03 · local/endpoint/hunts/002/findings.md:72 · local/endpoint/hunts/002/modules/messages.origins.md:202

`endpoint/src/endpoint/messages/origins.py:35`, `USER_INFORMATION`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 329459b.

## Fix

Look for the `@` once, before the colons are tried. Only the first line of the pattern changes, into these:

```python
    # The first "@" is looked for once here, not again after each ":".
    r"^(?:([^/?#@:]*:/+|[^/?#@]*//)(?=[^/?#@\[]*:)"
    r"(?=[^@]*@[^/?#&=]*(?:[/?#]|$))"
    # the rest of the pattern is unchanged
```

- **Tried:** yes, on top of messages.origins-02: every line of the script prints 0.01 s or less on 3.14, 3.12 and the oldest dependencies. The text shown, and where the pattern ends, are the same as before for 532,860 generated texts. The full suite passes on 3.14 and 3.12; ruff, mypy, pyright and the docstring check are clean.
- **Behavior changes:** none but the time
- **Trade-offs:** none
- **Rejected:** returning early where the text has no `@`: one in the query, as in `http://:::?a@b=c`, is still slow

## Test

In `endpoint/tests/test_messages.py`: `hide_credentials("http://" + ":" * 50_000 + tail)` for the tails nothing, `?a@b=c` and `@a=b/`, each in under a second of `time.process_time()`. All three fail without the fix, taking 36 s together.

## Verified

- Reproduced on 3.14, 3.12 and with the oldest dependencies. `.pages()` was run too: 0.5 s for 8,000 colons. An async `follow` of 8,000 colons stopped every other task for 0.5 s.
- The report said a redirect is not slow. It is, with `@a=b/` after the colons, so the title, problem, script and Context now cover it.
- Other shapes: 21 repeated pieces, among them `/`, `@`, `[`, `=`, `&`, `?`, `:1`, `:a` and `:@`, with 11 beginnings and 12 ends, about 3,000 characters each. Only `:`, `:1` and `:a` are slow today. With the fix nothing takes over 2 ms, and `LATE_PASSWORD` never did.
- Same text: every text of up to five characters from `a:/@?1=[` and a line break, with and without `http://`, and 400,000 random ones from 25 pieces of real URLs, on all three environments. No difference.
- The full suite with the fix and the test: 3219 passed on 3.14, 3211 on 3.12. With the oldest dependencies the examples `stripe` and `congress` fail, the same with and without the fix.
- Severity kept, now with its reason. `After` and the third test case are new.
