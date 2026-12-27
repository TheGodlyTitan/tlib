---
id: PERFORMANCE-0007
title: "Every cached GET parses JSON and decodes Base64 for the entire stored body"
type: performance
severity: low
status: fixed
where: "src/endpoint/engine/entries.py:25-58"
symbol: "read_entry"
files:
  - "src/endpoint/engine/entries.py"
  - "tests/test_cache.py"
depends: []
after: []
known_as:
  - "submission/HUNT-003/engine.entries-01"
question: "Format 3 stores bodies in JSON. Should new entries use binary framing with a legacy reader, making older clients miss new entries, or keep format 3 for mixed versions? Recommended: Use binary framing with a legacy reader to reduce decoding work and cache space."
answer: "2026-12-26: use the binary format for 0007."
note: ""
commits:
  - "1555bd39413bce4cf9107d287057c16483ef0729"
duplicate_of: ""
---

## Problem

A caller fetching a 1 MiB file with Client.request or AsyncClient.request and MemoryCache pays several milliseconds to unpack its cached bytes before each revalidation. Even a 200 replacement pays for decoding the previous body. The cache already accepts bytes.

## Evidence

Windows, 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run the following with PYTHONPATH set to the copied package src before and after running the scratch experiment below. One 200 primes the cache. All remaining calls receive 304. The median of seven batches of five complete calls is in milliseconds per call. The async measurement includes Runner.run. No network or disk cache.

~~~python
from statistics import median
from timeit import repeat
import asyncio
import endpoint
from endpoint import Client, AsyncClient, MemoryCache, Response
from endpoint.testing import MockTransport, AsyncMockTransport, Route
from endpoint.engine.entries import write_entry, read_entry

print(endpoint.__file__)
body = bytes(range(256)) * 4096
tag  = {"etag": "v1"}
full = Route("GET", "/data", content=body, headers=tag)
same = Route("GET", "/data", status=304)
item = write_entry(Response(200, tag, body))
assert read_entry(item).content == body
assert read_entry(item[:-1]) is None
print(len(item))

for kind, wire in ((Client, MockTransport), (AsyncClient, AsyncMockTransport)):
    transport = wire([same])
    transport.script(full)
    client = kind(host="https://api.test", transport=transport, cache=MemoryCache())
    with asyncio.Runner() as runner:
        def ask():
            value = client.request("GET", "/data", bytes)
            if kind is AsyncClient:
                return runner.run(value)
            return value

        assert ask() == body and ask() == body
        assert transport.last.headers["If-None-Match"] == "v1"
        times = repeat(ask, number=5, repeat=7)
        assert ask() == body and len(transport.calls) == 38
        print(kind.__name__, round(median(times) * 200, 4), "ms")
~~~

| Python and dependencies | Client before / after (ms) | AsyncClient before / after (ms) |
|---|---|---|
| 3.12.10 current | 6.6705 / 0.9176 | 7.6380 / 2.3572 |
| 3.14.3 current | 5.8537 / 0.6261 | 5.8114 / 0.8539 |
| 3.12.10 oldest | 7.3268 / 0.4975 | 8.9654 / 1.0362 |

Current httpx2, msgspec and pydantic were 2.18.1, 0.23.0 and 2.14.4. Oldest were 2.0.0, 0.18.4 and 2.4.2. The entry shrank from 1,398,159 to 1,048,638 bytes. Output, request counts, conditional headers and truncated-entry checks passed. Timing varies with host load. No Python 3.13 run.

## Cause

engine.exchange.exchange calls read_entry before sending If-None-Match. Each read parses a JSON string spanning the encoded body and converts it back to bytes. Each write expands the body into Base64 and copies it again into JSON.

## Context

Both client modes share exchange. Only cacheable GETs using a cache reach this path. Retain rejection of pre-3 entries, credential checks, ETag checks and Set-Cookie omission. Older readers treat the new frame as a miss. The size check detects truncation, not same-size corruption. No claim about transfer time, uncached calls or small bodies.

## Fix

Experiment only. Run once from the parent of a fresh endpoint copy. A prefix distinguishes framed entries, a single JSON line holds metadata and the remaining bytes hold the body. Keep the existing format marker for the trust rules. The test adjustment supplies a format-2 fixture directly since new values no longer parse as JSON.

~~~python
from pathlib import Path

path = Path("endpoint/src/endpoint/engine/entries.py")
text = path.read_text()
text = text.replace("b64decode, b64encode", "b64decode")
text = text.replace('return json.dumps({', 'return b"EP4\\n" + json.dumps({')
text = text.replace('"content": b64encode(response.content).decode("ascii"),', '"size": len(response.content),')
text = text.replace('}).encode("utf-8")', '}).encode("utf-8") + b"\\n" + response.content')
text = text.replace('entry = json.loads(stored)', '''if stored.startswith(b"EP4\\n"):
            end     = stored.index(b"\\n", 4)
            entry   = json.loads(stored[4:end])
            content = stored[end + 1:]
            if len(content) != entry["size"]:
                return None
        else:
            entry = json.loads(stored)
            if entry["format"] != ENTRY_FORMAT:
                return None
            content = b64decode(entry["content"], validate=True)''')
text = text.replace('content     = b64decode(entry["content"], validate=True),', 'content     = content,')
path.write_text(text, newline="\n")
path = Path("endpoint/tests/test_cache.py")
text = path.read_text().replace('json.dumps({**json.loads(value), "format": 2}).encode()', '''json.dumps({"format": 2, "headers": {"etag": '"1"'}, "content": "e30="}).encode()''')
path.write_text(text, newline="\n")
~~~

## Test

On Python 3.14.3 in scratch, python -B -m pytest -q tests/test_cache.py tests/test_execution.py passed all 387 tests with the fixture adjustment. Add explicit format-3 compatibility, empty and binary bodies, malformed metadata, missing delimiter and truncated or extended body cases. Compare identical mock revalidations as above.

## Verified

2026-12-25. Independent models verifier reproduced 1 MiB revalidation. Median ms before and after for sync and async respectively were 8.8694 to 0.4833 and 8.1772 to 0.6667 on 3.14, 8.8875 to 0.6397 and 10.6821 to 0.9628 on 3.12, 7.0388 to 0.5844 and 7.3775 to 0.9824 on minimum dependencies. Stored bytes fell from 1398159 to 1048638. ETag, counts and outputs matched. 387 tests passed on 3.14. Checked binary and empty bodies, cookies, legacy reads, older reader miss, format 2 rejection, broken metadata and length mismatches. Same-size body changes go undetected. Format decision pending. Python 3.13 unavailable.

2026-12-26. Author's own check of 1555bd3, not independent. One JSON line, then the raw body; an entry without a line break is read as the older format 3, so no prefix is needed. 1 MiB revalidation on 3.14, before to after: Client 5.14 to 0.49 ms, AsyncClient 5.24 to 0.61 ms; 100 bytes 0.150 to 0.135 ms. 3006 bodies read back the same through the old and new readers, and the old reader misses every new entry.

2026-12-26. Independent checker passed 1555bd3. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 1 MiB revalidation in us: Client 4984 to 607, AsyncClient 5263 to 784. 4000 damaged entries never raised. Baselines matched, with only TEST-0118 failing on minimum dependencies.
