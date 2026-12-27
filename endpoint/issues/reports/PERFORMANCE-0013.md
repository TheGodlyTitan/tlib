---
id: PERFORMANCE-0013
title: "Request construction rebuilds headers for empty overrides and looks up multipart metadata on GET"
type: performance
severity: low
status: fixed
where: "src/endpoint/engine/requests.py:100-109"
symbol: "build_call"
files:
  - "src/endpoint/engine/requests.py"
  - "tests/test_execution.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/engine.requests-01"
question: ""
answer: ""
note: ""
commits:
  - "b7373a9be956d8f47d9e69a2edfe2893e4654746"
duplicate_of: ""
---

## Problem

A plain GET with client headers but no overrides rebuilds the merged mapping twice, then constructs a case-insensitive lookup for a multipart check that cannot run. Both Client.request and AsyncClient.request pay this cost.

## Evidence

Windows at 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run in a fresh interpreter with PYTHONPATH pointing at the unmodified package src. The script compares the original implementation with an in-memory variant. env3.14 and env3.12 use Python 3.14.3 and 3.12.10 with httpx2 2.18.1, pydantic 2.14.4 and msgspec 0.23.0. envold uses 3.12.10 with 2.0.0, 2.4.2 and 0.18.4. No Python 3.13 available. Each row shows client, count of client headers and median microseconds per full mock call before and after. Eight alternating batches of 150 calls, with transport history cleared between batches. The async timing includes Runner.run. No network.

~~~python
from pathlib import Path
from statistics import median
from timeit import timeit
import asyncio

from endpoint import Client, AsyncClient, RequestOptions
from endpoint.testing import MockTransport, AsyncMockTransport, Route
from endpoint.engine import requests

source = Path(requests.__file__).read_text()
old = requests.build_call
source = source.replace("    merged = merge_headers(merged, headers)", """    if type(headers) is not dict or headers:
        merged = merge_headers(merged, headers)""")
source = source.replace("""    merged = merge_headers(merged, options.headers)
    label  = Headers(merged).get("Content-Type")""", """    if type(options.headers) is not dict or options.headers:
        merged = merge_headers(merged, options.headers)
    label = Headers(merged).get("Content-Type") if files else None""")
scope = vars(requests).copy()
exec(source, scope)
new = scope["build_call"]
route = Route("GET", "/a", content=b"ok")
with asyncio.Runner() as runner:
    for kind, wire in ((Client, MockTransport), (AsyncClient, AsyncMockTransport)):
        for size in (0, 32):
            transport = wire([route])
            headers = {f"X-Test-{i}": str(i) for i in range(size)}
            api = kind(host="https://test.local", transport=transport, headers=headers)
            def call():
                answer = api.request("GET", "/a", bytes)
                return answer if kind is Client else runner.run(answer)
            times = [[], []]
            for i in range(8):
                for j in (i % 2, 1 - i % 2):
                    requests.build_call = (old, new)[j]
                    assert call() == b"ok"
                    assert dict(transport.last.headers) == headers
                    times[j].append(timeit(call, number=150) * 1e6 / 150)
                    transport.calls.clear()
            print(kind.__name__, size, [round(median(t), 2) for t in times])
~~~

~~~text
env3.14
Client 0 [69.83, 67.98]
Client 32 [144.37, 121.81]
AsyncClient 0 [127.64, 127.08]
AsyncClient 32 [211.88, 179.66]
env3.12
Client 0 [99.4, 94.75]
Client 32 [155.71, 126.16]
AsyncClient 0 [124.42, 122.4]
AsyncClient 32 [192.09, 173.82]
envold
Client 0 [122.37, 119.94]
Client 32 [152.94, 132.73]
AsyncClient 0 [152.79, 147.05]
AsyncClient 32 [217.39, 204.14]
~~~

## Cause

After combining media and client headers, build_call unconditionally calls merge_headers twice more. Each call normalizes all names and recreates both a lookup and an output dictionary. It then constructs Headers to read Content-Type even when files is None.

## Context

Client, component and operation calls share this builder. Keep the first normalization and leave nonempty overrides and custom mappings on their original path. Only skip merging an exact empty dict. Preserve key spelling, insertion order, omissions via None, boundary detection and idempotency headers. No cached mutable state is needed. The gain is small on the zero-header control.

## Fix

Skip the two merges when their respective override is an empty dict and read the content type only when there are multipart files. See the measured variant above.

## Test

Compare final header items for casing conflicts, deletions, multipart boundaries and idempotency keys in both modes. Count merge calls on an unconfigured GET. In scratch 614 tests passed across test_lines, test_execution, test_encoding and test_messages with this and the line reader experiment on 3.14.

## Verified

2026-12-25. Independent models verifier observed three merges fall to one on both clients, preserving ordered items, overrides and deletions. A mutation dropping extra headers failed six operation cases. Median microseconds with 32 headers for sync and async on 3.14 were 169.48 to 151.69 and 369.50 to 430.32, on 3.12 were 248.55 to 212.82 and 439.39 to 319.68, and on minimum dependencies were 208 to 173.57 and 289.82 to 243.03. Async timings varied including the slower 3.14 sample. 614 tests passed on 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of b7373a9, not independent. Regression test failed before the fix and passes after. The two merges moved to resolve_headers since the report. With 0018, 3.14 median us per GET with 32 headers, before to after: Client 140 to 109, AsyncClient 199 to 161. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed b7373a9. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. With 0018, Client with 32 headers 136 to 107 us, AsyncClient 190 to 157. Baselines matched, with only TEST-0118 failing on minimum dependencies.
