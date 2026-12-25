---
id: SECURITY-0008
title: "HTTPX's request log shows a URL's fragment, and a token or password in it"
type: security
severity: serious
status: fixed
where: "src/endpoint/transports/log_filter.py:51"
symbol: "shown_url"
files:
  - "src/endpoint/transports/log_filter.py"
  - "tests/test_transports.py"
depends: []
after:
  - "SECURITY-0004"
known_as:
  - "HUNT-002/transports.log_filter-01"
question: ""
answer: ""
note: ""
commits:
  - "1598880b227665c04d48467755c0a3c2275145df"
duplicate_of: ""
---

## Problem

A call is given a URL with a fragment, or follows a redirect to one. Endpoint's errors leave the fragment out, but HTTPX's `INFO` log line for the same call shows it.

- **Actual:** `HTTP Request: GET https://a.test/x#access_token=SECRET`
- **Expected:** it is left out, as `hide_credentials` does: "Its query, fragment and password are left out."
- **Who meets it:** a client with `MAX_REDIRECTS` above 0 and HTTPX's log at `INFO`, whose server redirects to an address with a token in its fragment, as OAuth's implicit grant does (RFC 6749, section 4.2.2). Also anyone who passes such a link, or an address whose password is digits and then an unencoded `#`. No example does, so the use is unusual, but it shows a secret, which the scale calls serious.

## Evidence

```python
import logging, sys, httpx2
from endpoint import Request
from endpoint.transports import HTTPXTransport

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
wire = HTTPXTransport(transport=httpx2.MockTransport(lambda r: httpx2.Response(502)))
for url in ("https://a.test/x#access_token=SECRET", "http://user:12#SECRET@h.test/x"):
    request = Request("GET", url)
    wire.send(request)
    print("  as an error shows it:", request)
```

```text
HTTP Request: GET https://a.test/x#access_token=SECRET "HTTP/1.1 502 Bad Gateway"
  as an error shows it: GET https://a.test/x
HTTP Request: GET http://user:12#SECRET@h.test/x "HTTP/1.1 502 Bad Gateway"
  as an error shows it: GET http://user:12
```

The same on Python 3.14 and 3.12 with httpx2 2.18.1, on 3.12 with httpx2 2.0.0, and with the code before this batch.

From the public API, over a real loopback server that answers `/go` with `302` and `Location: /cb#access_token=SECRET`, `Client.request("GET", "/go", dict)` with `MAX_REDIRECTS = 2` logs this, and `AsyncClient` the same (`BASE` stands for the server's address):

```text
HTTP Request: GET BASE/go "HTTP/1.1 302 Found"
HTTP Request: GET BASE/cb#access_token=SECRET "HTTP/1.1 200 OK"
```

## Cause

`shown_url` removes the query and the user information with `copy_with`, and leaves the fragment.

## Context

- **Callers:** `URLFilter.filter` alone, for `send` and `stream`, blocking and async. Endpoint follows redirects itself (`redirect_request` in `endpoint/src/endpoint/engine/hops.py`), and each hop is one `send`
- **Same fault elsewhere:** none known; `hide_credentials` drops the fragment
- **Must keep working:** `test_httpxs_log_hides_what_an_error_hides` and `test_an_applications_own_use_of_httpx_is_logged_as_before`
- **Useful:** a fragment is never sent, so the log line loses nothing about the request

Legacy HUNT-002/transports.log_filter-01 · local/endpoint/hunts/002/findings.md:66 · local/endpoint/hunts/002/modules/transports.log_filter.md:6

`endpoint/src/endpoint/transports/log_filter.py`, `shown_url`

Baseline 6d97b68b0d02. Recorded outcome open. Location resolved at a16c9bb1993d2291f66aa832de88392b7e35965d.

Candidate paths src/endpoint/transports/log_filter.py, tests/test_transports.py

## Fix

```python
    return url.copy_with(query=None, fragment=None, userinfo=b"")
```

Say in the docstrings of the module, `URLFilter` and `hide_queries` that the fragment is removed too.

- **Tried:** yes, the line above in a scratch copy of 501f08d. The tests in `endpoint/tests` pass on 3.14, 3.12 and the oldest dependencies. ruff, mypy, pyright and the docstring check are clean.
- **Behavior changes:** a fragment no longer shows in HTTPX's log for Endpoint's calls, nor does a bare `#` at the end of a URL. Every other URL is logged as before
- **Trade-offs:** none
- **Rejected:** none

## Test

Add both addresses to `test_httpxs_log_hides_what_an_error_hides`, expecting `https://a.test/x` and `http://user:12`.

## Verified

- Ran the script on 3.14 and 3.12 with httpx2 2.18.1 and on 3.12 with 2.0.0. The output is as shown, and with the fix neither line has `SECRET`.
- Ran the redirect, a link with a fragment and a complete URL with a query and a fragment over a loopback server, with `Client` and `AsyncClient`, in the same three environments. Each leaks before the fix and none after. The server receives the same paths, and the application's own `httpx2.get` still logs its query and fragment.
- Compared the log line before and after the fix for 13 other URLs (ports, IPv6, percent-encoding, an international host, `@` in a path, user information, an empty query). Only one ending in a bare `#` changed.
- The two new cases of **Test** fail 8 times without the fix and pass with it.
- Added the redirect, which makes the severity stand: the report had said that no known API sends such a link. No question: nothing a caller receives or sends changes.

Prior recovery note preserved from the handoff. Three docstrings in the file name only the query and user information; correct them too, as **Fix** says. STATE: fixed on endpoint-002/transports.log_filter-01 (258e49b), not merged, check unfinished. Do not fix again: check it. Not done: undoing the source to see the test fail, the redirect over a real server, streams and async. Check this first, it is serious

2026-12-24. Independent recovery check passed. Removing fragment redaction caused eight failures. All 46 focused checks passed after restoration. Loopback redirects, direct requests and streams across both clients exposed eight fragments before and zero after in each of the current and oldest dependency environments. Paths and application HTTPX logs stayed unchanged. Integrated baseline on Python 3.12.10 (3470 passed, 15 skipped, 2 xfailed) and 3.14.3 (3484 passed, 1 skipped, 2 xfailed). Ruff, mypy and Pyright clean. Docstrings had three existing review items.
