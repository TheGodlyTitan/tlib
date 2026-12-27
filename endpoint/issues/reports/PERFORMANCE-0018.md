---
id: PERFORMANCE-0018
title: "A literal request path is parsed and rendered as a template on each call"
type: performance
severity: low
status: fixed
where: "src/endpoint/messages/addresses.py:83-128"
symbol: "fill_address"
files:
  - "src/endpoint/messages/addresses.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/messages.addresses-01"
question: ""
answer: ""
note: ""
commits:
  - "eb73933f7ec390eaac4bb89ab94b5a8503cc0044"
duplicate_of: ""
---

## Problem

An ordinary Client.request or AsyncClient.request for /cards parses the supplied path, checks for placeholders and runs substitution even when no value can be replaced. With a root prefix and this normalized literal address, the result is the input.

## Evidence

Windows at 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run with PYTHONPATH pointing to the original src in a fresh process. Only the client binding of fill_address changes between variants. Each row gives median microseconds before and after over ten alternating batches of 250. Lambda measures url_for alone. Call includes the transport and async Runner.run where applicable. The fixed slash parse reported separately in PERFORMANCE-0011 remains in both variants.

~~~python
from statistics import median
from timeit import timeit
from pathlib import Path
import asyncio

from endpoint import AsyncClient, Client
from endpoint.clients import base
from endpoint.messages import addresses
from endpoint.testing import MockTransport, AsyncMockTransport, Route

old = addresses.fill_address
source = Path(addresses.__file__).read_text()
source = source.replace('    start = re.search("[?#]", path)', '''    if (prefix.template == "/" and type(path) is str
            and type(values) is dict and not values
            and type(bound) is dict and not bound
            and path.startswith("/") and not path.endswith("//")
            and "{" not in path and "}" not in path
            and "?" not in path and "#" not in path):
        return path
    start = re.search("[?#]", path)''')
scope = vars(addresses).copy()
exec(source, scope)
new = scope["fill_address"]
route = Route("GET", "/cards", content=b"ok")
with asyncio.Runner() as runner:
    for kind, wire in ((Client, MockTransport), (AsyncClient, AsyncMockTransport)):
        transport = wire([route])
        api = kind(host="https://test.local", transport=transport)
        def call():
            answer = api.request("GET", "/cards", bytes)
            return answer if kind is Client else runner.run(answer)
        for fn in (lambda: api.url_for("/cards", {}), call):
            times = [[], []]
            for i in range(10):
                for j in (i % 2, 1 - i % 2):
                    base.fill_address = (old, new)[j]
                    assert fn() == (b"ok" if fn is call else "https://test.local/cards")
                    times[j].append(timeit(fn, number=250) * 4000)
                    if fn is call:
                        assert len(transport.calls) == 251
                        transport.calls.clear()
            print(kind.__name__, fn.__name__, [round(median(t), 3) for t in times])
~~~

env3.14 and env3.12 use Python 3.14.3 and 3.12.10 with httpx2 2.18.1, pydantic 2.14.4 and msgspec 0.23.0. envold uses 3.12.10 with 2.0.0, 2.4.2 and 0.18.4. No Python 3.13 available.

~~~text
env3.14
Client <lambda> [13.102, 4.465]
Client call [116.014, 106.774]
AsyncClient <lambda> [13.0, 5.295]
AsyncClient call [199.173, 173.597]
env3.12
Client <lambda> [22.321, 8.339]
Client call [122.875, 116.243]
AsyncClient <lambda> [11.164, 4.216]
AsyncClient call [165.605, 149.542]
envold
Client <lambda> [9.535, 3.736]
Client call [86.959, 76.655]
AsyncClient <lambda> [9.511, 3.786]
AsyncClient call [147.029, 133.468]
~~~

## Cause

fill_address splits the query and calls _fill_path. This constructs a new PathTemplate for the supplied path, joins it to the prefix, checks names and renders the same literal string.

## Context

Client and component URL builders share fill_address. The root prefix parse is a separate cost. A template, non-root prefix, absolute address, trailing double slash, query, fragment, supplied values or custom mappings need the existing path. No user URL is cached.

## Fix

Return a normalized literal path unchanged under the narrow conditions in the experiment. Also check that the root prefix has no params if supporting explicitly constructed templates with inconsistent metadata.

## Test

Compare root literals, repeated trailing slashes, malformed placeholders, absolute URLs, parameters and query strings against the original. With all three request and stream experiments applied, 876 tests passed on 3.14 across test_client, test_messages, test_execution, test_layers, test_lines and test_encoding.

## Verified

2026-12-25. Independent models verifier requires an additional guard in the experiment above. Insert 'and not prefix.params' immediately after the prefix.template comparison. Without it a directly constructed root prefix with parameter x incorrectly skips the missing-value error. The guard restored the error, passed 876 tests and retained speedups on 3.14. Median synchronous URL and full call times in microseconds were 15.832 to 6.120 and 79.558 to 68.975. Async values were 10.417 to 3.893 and 142.471 to 130.203. The original experiment matched 1651 normal prefix cases including repeated slashes, malformed placeholders, absolute paths and queries. Its sync and async calls on 3.12 were 104.1 to 78.122 and 189.857 to 160.975, with minimum dependencies 122.654 to 106.4 and 225.191 to 198.964. Use the corrected version for the combined run. Python 3.13 unavailable.

2026-12-26. Author's own check of eb73933, not independent. Regression test failed before the fix and passes after. Has the prefix.params guard Verified asked for. 3.14 median us, before to after: literal path 6.2 to 0.6, path with a value 8.9 to 9.0. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed eb73933. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. /cards 6.13 to 0.61 us. A relative path with a query is slower inside fill_address, filed separately. Baselines matched, with only TEST-0118 failing on minimum dependencies.
