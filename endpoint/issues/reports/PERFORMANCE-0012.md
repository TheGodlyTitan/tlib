---
id: PERFORMANCE-0012
title: "Reading streamed lines builds temporary lists even when a chunk completes no line"
type: performance
severity: low
status: fixed
where: "src/endpoint/messages/lines.py:59-66"
symbol: "LineReader.feed"
files:
  - "src/endpoint/messages/lines.py"
  - "tests/test_lines.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/messages.lines-01"
question: ""
answer: ""
note: ""
commits:
  - "d4960aaacccc4a03452cfe338528da678f08b2da"
duplicate_of: ""
---

## Problem

Both Stream.iter_lines and AsyncStream.iter_lines split each decoded fragment and unpack it into another list. Even a chunk that yields no text adds a reference to the pending line. A long record delivered in many chunks pays this cost repeatedly.

## Evidence

Windows at 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run in a fresh interpreter with PYTHONPATH pointing at the unmodified package src. The script compares the original implementation with an in-memory variant. env3.14 and env3.12 use Python 3.14.3 and 3.12.10 with httpx2 2.18.1, pydantic 2.14.4 and msgspec 0.23.0. envold uses 3.12.10 with 2.0.0, 2.4.2 and 0.18.4. No Python 3.13 available. Median milliseconds per complete read from eight alternating batches of two. Rows for each case alternate blocking and async. First component before, second after. The 16,384 chunks form one 512 KiB line. The two large chunks contain 65,536 short lines. The four-chunk control includes a split CRLF. Final numbers are peak traced bytes before and after for 100,000 empty chunks then one line. This stress control isolates bookkeeping, not ordinary HTTPX traffic.

~~~python
from statistics import median
from timeit import timeit
from pathlib import Path
import asyncio

from endpoint import Stream, AsyncStream, Response
from endpoint.messages import lines

old = lines.LineReader.feed
source = Path(lines.__file__).read_text()
start  = source.index("        first, *others")
end    = source.index("        return lines", start)
source = source[:start] + '''        if not final and "\\n" not in text:
            if text:
                self.partial.append(text)
            return []
        lines = text.split("\\n")
        if self.partial:
            self.partial.append(lines[0])
            lines[0] = "".join(self.partial)
        tail = lines.pop()
        self.partial = [tail] if tail else []
        if final and tail:
            lines.append(tail)
''' + source[end:]
scope = vars(lines).copy()
exec(source, scope)
new = scope["LineReader"].feed
head = Response(200, {})
async def later():
    for chunk in chunks:
        yield chunk
async def close():
    pass
async def async_read():
    stream = AsyncStream(head, later(), close)
    result = [line async for line in stream.iter_lines()]
    assert stream.closed
    return result
def read():
    stream = Stream(head, iter(chunks), lambda: None)
    result = list(stream.iter_lines())
    assert stream.closed
    return result
with asyncio.Runner() as runner:
    for chunks in ([b"a" * 32] * 16384, [b"x\n" * 32768] * 2, [b"one\r", b"\ntwo\n", b"", b"last"]):
        for call in (read, lambda: runner.run(async_read())):
            lines.LineReader.feed = old
            expected = call()
            times = [[], []]
            for i in range(8):
                for j in (i % 2, 1 - i % 2):
                    lines.LineReader.feed = (old, new)[j]
                    assert call() == expected
                    times[j].append(timeit(call, number=2) * 500)
            print(len(chunks), [round(median(t), 4) for t in times])
import tracemalloc
chunks = [b""] * 100000 + [b"x\n"]
for method in (old, new):
    lines.LineReader.feed = method
    tracemalloc.start()
    assert read() == ["x"]
    print(tracemalloc.get_traced_memory()[1])
    tracemalloc.stop()
~~~

~~~text
env3.14
16384 [13.7714, 11.4842]
16384 [22.8829, 20.4806]
2 [3.4126, 2.9557]
2 [18.8514, 17.9342]
4 [0.0172, 0.0156]
4 [0.0804, 0.0797]
802205
1325
env3.12
16384 [13.5295, 10.9548]
16384 [20.1055, 17.3614]
2 [3.9133, 3.4047]
2 [13.6232, 12.623]
4 [0.0142, 0.0126]
4 [0.0713, 0.0687]
802227
1277
envold
16384 [13.7182, 10.7931]
16384 [20.0431, 17.462]
2 [3.7237, 3.2882]
2 [15.0785, 15.068]
4 [0.0234, 0.0196]
4 [0.1008, 0.0966]
802227
1277
~~~

## Cause

Every feed splits the decoded text, materializes the starred remainder, appends the first piece even when empty and reconstructs a list when there are complete lines.

## Context

Both stream implementations share LineReader. Keep IncrementalNewlineDecoder in charge of byte sequences, CRLF and line endings. Do not skip decoding empty input or the final state check. No quadratic behavior was found. The time improvement for async short lines was small and variable.

## Fix

Keep only nonempty decoded fragments until a line ends. Reuse the split list for complete lines and join the first fragment with any previous pieces, as in the experiment.

## Test

Check empty chunks between partial characters, a split CRLF, blank lines, final unterminated lines, invalid charsets and stream closure. Repeated empty chunks should leave no accumulated empty fragments. In scratch 614 tests passed across test_lines, test_execution, test_encoding and test_messages with this and the header experiment on 3.14.

## Verified

2026-12-25. Independent models verifier reproduced long-line sync and async medians in milliseconds. 3.14 gave 13.87 to 11.91 and 24.99 to 21.38, 3.12 gave 16.10 to 11.75 and 24.46 to 22.37, minimum dependencies gave 21.28 to 18.59 and 25.01 to 21.19. Allocation peaks reproduced. Short async lines varied. 614 tests passed on 3.14 with the headers change. Python 3.13 unavailable.

2026-12-26. Author's own check of d4960aa, not independent. Regression test failed before the fix and passes after. 3.14 median us, before to after: one line in 4096 chunks 3129 to 2636, 65536 short lines 849 to 562. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed d4960aa. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 4096 chunks 3046 to 2509 us. Baselines matched, with only TEST-0118 failing on minimum dependencies.
