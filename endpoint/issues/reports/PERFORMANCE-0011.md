---
id: PERFORMANCE-0011
title: "Client.url_for reparses the fixed root path on every imperative request"
type: performance
severity: low
status: fixed
where: "src/endpoint/clients/base.py:333-351"
symbol: "BaseClient.url_for"
files:
  - "src/endpoint/clients/base.py"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "submission/HUNT-003/clients.base-01"
question: ""
answer: ""
note: ""
commits:
  - "f0d0d8091e8a62da0491b7ad5b6564ab37304fc2"
duplicate_of: ""
---

## Problem

Client.request and AsyncClient.request both parse the fixed slash prefix anew, even when the path is already a complete URL. Reusing the frozen ROOT_PATH would avoid that work while still parsing the supplied path where needed.

## Evidence

Windows, 5999c726020e3be5e4c405f155e249b5ee9c3d7b. In a scratch copy with PYTHONPATH set to the copied src, run the script before and after the substitution below.

~~~python
from statistics import median
from timeit import repeat
from unittest.mock import patch

from endpoint import AsyncClient, Client
from endpoint.messages import PathTemplate
from endpoint.testing import AsyncMockTransport, MockTransport, Route

route = Route("GET", "/a", content=b"ok")
for kind, wire in ((Client, MockTransport), (AsyncClient, AsyncMockTransport)):
    api = kind(host="https://api.test", transport=wire([route]))
    with patch.object(PathTemplate, "parse", wraps=PathTemplate.parse) as spy:
        for _ in range(100):
            assert api.url_for("/a", {}) == "https://api.test/a"
        print(kind.__name__, spy.call_count)
    samples = repeat('api.url_for("/a", {})', globals=globals(), number=5000, repeat=7)
    print(round(median(samples) * 200, 3), "us")
    assert api.url_for("/{x}", {"x": "a b"}) == "https://api.test/a%20b"
    assert api.url_for("https://other.test/a", {}) == "https://other.test/a"
    if kind is Client:
        assert api.request("GET", "/a", bytes) == b"ok"
~~~

For 100 URL builds, calls to PathTemplate.parse fell from 200 to 100 in each mode. Times are median microseconds per url_for call over seven runs of 5,000. These are URL construction timings only.

| Environment | Client before / after | AsyncClient before / after |
|---|---|---|
| Python 3.12.10 | 14.166 / 9.249 | 15.648 / 12.832 |
| Python 3.14.3 | 16.508 / 9.601 | 14.208 / 8.691 |
| Python 3.12.10 with oldest dependencies | 11.843 / 7.166 | 11.999 / 8.146 |

Current httpx2, msgspec and pydantic were 2.18.1, 0.23.0 and 2.14.4. Oldest were 2.0.0, 0.18.4 and 2.4.2. No Python 3.13 run. Both versions returned identical URLs and mock response bytes.

## Cause

BaseClient.url_for calls PathTemplate.parse("/") before fill_address. This repeats normalization, placeholder checks, regular expression searches and allocation for a constant.

## Context

The caller-supplied path still needs validation. BaseComponent already uses ROOT_PATH. The client prefix has no parameters and PathTemplate is frozen. Declared operations and follow calls do not use this client method.

## Fix

In clients/base.py import ROOT_PATH from endpoint.messages in place of PathTemplate. Replace the fixed parse expression with ROOT_PATH. Pass it directly to fill_address.

## Test

Count slash parses for repeated non-root requests, then verify placeholder encoding, invalid templates and absolute URL handling on both clients.

## Verified

2026-12-25. Independent models verifier saw 200 parses fall to 100 for 100 calls on both clients in all three environments. Outputs matched. Median microseconds before and after for sync and async respectively were 17.970 to 8.057 and 15.643 to 6.748 on 3.14, 11.676 to 9.003 and 10.557 to 13.380 on 3.12, 10.432 to 7.271 and 10.020 to 7.159 on minimum dependencies. The slower async sample illustrates timing variability. ROOT_PATH is frozen and caller paths still go through validation. 102 client tests passed on 3.14. Python 3.13 unavailable.

2026-12-26. Checked by a session that did not write the fix. PathTemplate.parse calls for 100 url_for calls were 200 on both clients at f0d0d80's parent and 100 at f0d0d80. Placeholder encoding and complete URLs matched. Full suite on that commit: 4540 passed on 3.14, 4519 on 3.12.
