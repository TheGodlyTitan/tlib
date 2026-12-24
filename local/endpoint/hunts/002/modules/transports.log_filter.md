# Module: transports.log_filter

- Stage: hunted
- File: endpoint/src/endpoint/transports/log_filter.py

## transports.log_filter-01: HTTPX's request log shows a URL's fragment, and a token or password in it

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/transports/log_filter.py`, `shown_url`
- Files: `endpoint/src/endpoint/transports/log_filter.py`, `endpoint/tests/test_transports.py`
- Depends: none
- After: messages.origins-02
- Question: none
- Note: none
- Verdict: none

### Problem

A call is given a URL with a fragment. Endpoint's errors leave the fragment out, but HTTPX's `INFO` log line for the same call shows it.

- **Actual:** `HTTP Request: GET https://a.test/x#access_token=SECRET`
- **Expected:** it is left out, as `hide_credentials` does: "Its query, fragment and password are left out."
- **Who meets it:** anyone with HTTPX's log at `INFO` who follows a link with a token in its fragment, or gives an address whose password is digits and then an unencoded `#`. No known API sends such a link. It is serious only because the scale counts any reachable use that shows a secret.

### Evidence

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

### Cause

`shown_url` removes the query and the user information with `copy_with`, and leaves the fragment.

### Context

- **Callers:** `URLFilter.filter` alone, for `send` and `stream`, blocking and async
- **Same fault elsewhere:** none known; `hide_credentials` drops the fragment
- **Must keep working:** `test_httpxs_log_hides_what_an_error_hides` and `test_an_applications_own_use_of_httpx_is_logged_as_before`
- **Useful:** a fragment is never sent, so the log line loses nothing about the request

### Fix

```python
    return url.copy_with(query=None, fragment=None, userinfo=b"")
```

- **Tried:** no
- **Behavior changes:** a fragment no longer shows in HTTPX's log for Endpoint's calls
- **Trade-offs:** none
- **Rejected:** none

### Test

Add both addresses to `test_httpxs_log_hides_what_an_error_hides`, expecting `https://a.test/x` and `http://user:12`.

### Verified

## Checked

What was tested in this module and held up. No suspicions.
