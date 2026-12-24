# messages.async_stream
Verdict: minor changes
Verified: 2026-12-23, 6 confirmed, 0 revised, 0 rejected

## messages.async_stream-01: A break out of the loop closes the stream, so the rest cannot be read
- Verdict:   confirmed -- reproduced over a socket on 3.12 and 3.14; with the fix the read gives 133 bytes and the suite passes
- Final severity: medium
- Correction: One sentence of the trade-off is too strong: a read after a `break` out of `iter_lines` does not always raise. A small `Content-Length` body reads as `b""`, today and with the fix (see messages.stream-01).
- Decision: The same question as messages.stream-01: decide both modes together.
- Where:     `AsyncStream.__aiter__`, lines 56-62. `read`, line 86. Class Notes, lines 33-34.
- Type:      bug
- Severity:  medium
- Problem:   `read()` says it returns "the whole remaining body". That invites a caller to take the first chunk, then read the rest. An example is checking the magic bytes of a download such as the GitHub example's `download`. It fails, even inside `async with`. The `break` drops the `__aiter__` generator. asyncio then closes that generator at the next `await`, and its `finally` closes the response. The next read raises `TransportError` with an empty message ("GET http://... failed: "), so it looks like a network fault. The module docstring of `messages.stream` names only two things that close a stream: reading to the end, and leaving the `with` block. The blocking `Stream` is worse (messages.async_stream-E1).
- Evidence:  Real `AsyncHTTPXTransport` against a loopback server that sends 20 chunks of 7 bytes. Python 3.12 and 3.14 give the same result.

```python
import asyncio, socket, threading, time
from endpoint import AsyncHTTPXTransport, Request
from endpoint.messages import OpMethod

def serve(sock):
    while True:
        c, _ = sock.accept()
        def h(c):
            try:
                c.recv(65536)
                c.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n")
                for i in range(20):
                    d = b"line%02d\n" % i
                    c.sendall(b"%x\r\n%s\r\n" % (len(d), d))
                    time.sleep(0.01)
                c.sendall(b"0\r\n\r\n")
            except OSError:
                pass
        threading.Thread(target=h, args=(c,), daemon=True).start()

s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen()
threading.Thread(target=serve, args=(s,), daemon=True).start()
url = f"http://127.0.0.1:{s.getsockname()[1]}/"

async def main():
    async with AsyncHTTPXTransport() as t:
        async with await t.stream(Request(OpMethod.GET, url)) as stream:
            async for chunk in stream:
                break
            print(len((await stream.read()).content))

asyncio.run(main())
```

Output: `endpoint.errors.transport.TransportError: GET http://127.0.0.1:49904/ failed: ` (empty reason). With the fix below it prints `133`.

- Fix:       Close when the body ends or fails, not when the loop is left. `close` and `__aexit__` still close an unfinished stream.

```python
    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            async for chunk in self._chunks:
                yield chunk
        except GeneratorExit:
            # A break: what is left can still be read.
            raise
        except BaseException:
            await self.close()
            raise
        await self.close()
```

and in the class Notes:

```
    Use the ``async with`` form. Breaking out of a bare ``async for``
    leaves the connection open until the stream is closed or collected.
```

  Tested alone on a copy: 1603 passed, 1 skipped on 3.14; 1601 passed, 3 skipped on 3.12; ruff and mypy pass.
- Trade-off: Without `async with`, a caller who breaks and keeps the stream object now holds the connection until `close()`, or until the stream is dropped. Measured on the pool: stream dropped after a bare break, the connection is released before and after the fix; stream kept, released before (`closed=True`, `[]`), held after (`closed=False`, one `ACTIVE` connection). The same holds when the caller's own loop body raises in a bare loop: `closed` was `True`, is now `False`. A test that asserts `transport.streams[0].closed` right after a bare break would now fail. Breaking out of `iter_lines` is unchanged: its own `finally` still closes, and a read after it still raises. No public signature changes. Time per chunk over 500,000 chunks is unchanged (463 and 485 ns before, 479 and 470 ns after). The alternative is to keep the behaviour and only say in `read` and the Notes that a stream can be looped over once. That leaves the misleading `TransportError`.
- Test:      Passes with the fix, fails today.

```python
def test_reading_after_a_break_gives_the_rest():
    async def main():
        async def chunks():
            yield b"a"
            yield b"b"

        async def closer():
            pass

        async with AsyncStream(Response(200), chunks(), closer) as stream:
            async for _ in stream:
                break
            await asyncio.sleep(0.01)
            assert not stream.closed
            assert (await stream.read()).content == b"b"

    asyncio.run(main())
```

## messages.async_stream-02: Nothing checks that a failed or cancelled bare loop closes the stream
- Verdict:   confirmed -- mutation 3 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `AsyncStream.__aiter__`, lines 58-62
- Type:      test
- Severity:  low
- Problem:   If `__aiter__` closed only after the last chunk, a network error or a cancel in a loop without `async with` would leave the connection held. The whole suite still passes with that change. messages.async_stream-01 rewrites these lines, so this test should guard it.
- Evidence:  Mutation 3: 1603 passed, 1 skipped.
- Fix:       Add the test below to `tests/`. No source change.

```python
@pytest.mark.parametrize("error", [OSError, asyncio.CancelledError])
def test_a_bare_loop_that_fails_closes_the_stream(error):
    async def main():
        closed = []

        async def chunks():
            yield b"a"
            raise error

        async def closer():
            closed.append(True)

        stream = AsyncStream(Response(200), chunks(), closer)
        with pytest.raises(error):
            async for _ in stream:
                pass
        assert closed

    asyncio.run(main())
```

- Trade-off: None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutation 3.
- Test:      The test above.

## messages.async_stream-03: Nothing checks that closing twice releases once
- Verdict:   confirmed -- mutations 10 and 13 pass the full `tests` folder and fail the proposed test
- Final severity: low
- Where:     `AsyncStream.close`, lines 91-95
- Type:      test
- Severity:  low
- Problem:   The docstring says "Calling it twice is safe". The constructor is public, so a closer may not be safe to run twice. Removing the guard, or setting `closed` after the await (two tasks closing at once would both release), passes the whole suite.
- Evidence:  Mutations 10 and 13: each 1603 passed, 1 skipped.
- Fix:       Add the test below. No source change.

```python
def test_closing_twice_releases_once():
    async def main():
        closed = []

        async def closer():
            await asyncio.sleep(0.01)
            closed.append(True)

        async def chunks():
            yield b""

        stream = AsyncStream(Response(200), chunks(), closer)
        await asyncio.gather(stream.close(), stream.close())
        await stream.close()
        assert closed == [True]

    asyncio.run(main())
```

- Trade-off: None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutations 10 and 13.
- Test:      The test above.

## messages.async_stream-04: Nothing checks that leaving the with block closes an unread stream
- Verdict:   confirmed -- mutation 15 passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `AsyncStream.__aexit__`, lines 100-106
- Type:      test
- Severity:  low
- Problem:   `async with` is the form the docstring tells callers to use. If `__aexit__` stopped closing, a block left before any read would hold the connection. The suite still passes, because its early exits read a chunk first, and dropping the loop then closes the stream. After messages.async_stream-01, `__aexit__` is the only thing that closes after a break.
- Evidence:  Mutation 15: 1603 passed, 1 skipped.
- Fix:       Add the test below. No source change.

```python
def test_leaving_the_with_block_unread_closes_the_stream():
    async def main():
        closed = []

        async def chunks():
            yield b"a"

        async def closer():
            closed.append(True)

        async with AsyncStream(Response(200), chunks(), closer):
            pass
        assert closed == [True]

    asyncio.run(main())
```

- Trade-off: None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutation 15.
- Test:      The test above.

## Elsewhere
### messages.async_stream-E1: A blocking stream read after a break returns an empty body with no error
- Verdict:   confirmed -- reproduced; covered by messages.stream-01
- Final severity: medium
- Owner: messages.stream-01
- Module:    messages.stream
- Severity:  medium
- Problem:   `Stream.__iter__` uses `yield from self._chunks`. A `break` drops the generator, which closes the inner chunk generator too and then the response. A later `read()` or loop finds a finished generator. It returns `b""` as if the body had ended. The caller silently loses the rest of the body. The fix should match messages.async_stream-01: do not close on `GeneratorExit`, and do not delegate with `yield from`, because delegation closes the inner generator.
- Evidence:  Same loopback server as messages.async_stream-01 (140 bytes sent), with `HTTPXTransport`:

```python
with HTTPXTransport() as t:
    with t.stream(Request(OpMethod.GET, url)) as stream:
        for chunk in stream:
            break
        print(len(stream.read().content))
```

Output on 3.12 and 3.14: `0`.

### messages.async_stream-E2: A closed mock stream can still be read
- Verdict:   confirmed -- reproduced; testing.transport-01 covers it for a stream closed before it is read
- Final severity: low
- Correction: testing.transport-01 checks `closed` only when the chunk generator starts. A mock stream read in part and then closed still gives the rest (198976 of 200000 bytes with its fix and the stream fixes applied). Check `opened.closed` before each chunk to close that gap. Its fix passes `tests` and `examples` with this batch.
- Owner: testing.transport-01
- Module:    testing.async_transport (and testing.transport)
- Severity:  low
- Problem:   The mock closer does nothing and the mock chunks ignore it. A test of code that reads after `close()` passes, and the same code raises with a real transport.
- Evidence:

```python
import asyncio
from endpoint import Request
from endpoint.messages import OpMethod
from endpoint.testing import AsyncMockTransport, Route

async def main():
    t = AsyncMockTransport([Route.json("GET", "/x", [1, 2, 3])])
    st = await t.stream(Request(OpMethod.GET, "https://h.test/x"))
    await st.close()
    print((await st.read()).content)

asyncio.run(main())
```

Output: `b'[1, 2, 3]'`. The real `AsyncHTTPXTransport` raises `TransportError ... Attempted to read or stream content, but the stream has been closed.` The blocking mock is built the same way (`testing/transport.py` lines 50-55); it was read, not run.

## Mutations
The unmutated copy passed first: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x` on 3.14.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 52 | `closed` starts `True` | tests | caught | |
| 2 | 62 | `__aiter__` never closes | tests | caught | |
| 3 | 58-62 | `__aiter__` closes only after the last chunk (no `finally`) | tests | survived | messages.async_stream-02 |
| 4 | 60 | `__aiter__` yields `chunk[:-1]` | tests | caught | |
| 5 | 77 | `iter_lines` uses `LineReader(None)` | tests | caught | |
| 6 | 81-82 | `iter_lines` drops the final feed | tests | caught | |
| 7 | 81 | final feed uses `final=False` | tests | caught | |
| 8 | 84 | `iter_lines` never closes itself | tests | caught | |
| 9 | 89 | `read` returns the head without the body | tests | caught | |
| 10 | 93 | `close` guard removed (`if True`) | tests | survived | messages.async_stream-03 |
| 11 | 94 | `close` never sets `closed` | tests | caught | |
| 12 | 95 | `close` does not await the closer | tests | caught | |
| 13 | 94-95 | `closed` set after the closer is awaited | tests | survived | messages.async_stream-03 |
| 14 | 98 | `__aenter__` returns `None` | tests | caught | |
| 15 | 106 | `__aexit__` does not close | tests | survived | messages.async_stream-04 |
| 16 | 106 | `__aexit__` returns `True` (swallows errors) | tests | survived | No test needed: mypy rejects it ("No return value expected") because the method is typed `-> None`. |

## Considered and kept
- A second `read()` returns an empty body. `read` returns what remains, and nothing remains. httpx would raise here, but no byte is lost.
- `iter_lines` closes in its own `finally` although `__aiter__` also closes. It is needed: an unknown charset fails before the loop starts, and a decode error leaves the `__aiter__` generator suspended. Mutation 8 is caught.
- `close` sets `closed` before awaiting the closer, so a failed close is not retried. This stops two tasks releasing at once. A cancel during `read()` on a real connection left the pool empty.
- `read` and `iter_lines` leave transport errors to the chunk iterator. The transports translate them there.
- `__aiter__` is typed `AsyncIterator`, not `AsyncGenerator`. Callers need only to loop.

## Unproven
- A closer that raises inside `__aiter__` or `iter_lines` would replace the body error that was in flight. `raw.aclose` is not wrapped by `translate_errors`. To settle it, find a real fault that makes `httpx2.Response.aclose` raise.
