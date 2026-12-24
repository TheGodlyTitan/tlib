# Module: messages.async_stream

- Stage: verified
- File: endpoint/src/endpoint/messages/async_stream.py

## messages.async_stream-01: A break out of the loop closes the stream, so the rest cannot be read

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/messages/async_stream.py:56-62`, `endpoint/src/endpoint/messages/async_stream.py:86`, `endpoint/src/endpoint/messages/async_stream.py:33-34`. `AsyncStream.__aiter__`, lines 56-62. `read`, line 86. Class Notes, lines 33-34.
- Files: `endpoint/src/endpoint/messages/async_stream.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- Note: none

### Problem

`read()` says it returns "the whole remaining body". That invites a caller to take the first chunk, then read the rest. An example is checking the magic bytes of a download such as the GitHub example's `download`. It fails, even inside `async with`. The `break` drops the `__aiter__` generator. asyncio then closes that generator at the next `await`, and its `finally` closes the response. The next read raises `TransportError` with an empty message ("GET http://... failed: "), so it looks like a network fault. The module docstring of `messages.stream` names only two things that close a stream: reading to the end, and leaving the `with` block. The blocking `Stream` is worse (messages.async_stream-E1 (now messages.stream-01)).

### Evidence

Real `AsyncHTTPXTransport` against a loopback server that sends 20 chunks of 7 bytes. Python 3.12 and 3.14 give the same result.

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

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/async_stream.py:32-35`:

```python
    -----
    Use the ``async with`` form. Breaking out of a bare ``async for``
    leaves the connection open until the iterator is collected.

```

`endpoint/src/endpoint/messages/async_stream.py:55-63`:

```python

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            async for chunk in self._chunks:
                yield chunk
        finally:
            await self.close()

```

`endpoint/src/endpoint/messages/async_stream.py:85-87`:

```python

    async def read(self) -> Response:
        """Return the response with the whole remaining body in it."""
```

### Context

- **Callers:** `AsyncStream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:73`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/awaited.py:63`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263` and 5 more places. Found by searching for the name.
- **Related findings:** messages.stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_twin.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- testing.transport-01 depends on the stream changes of phase 4 and on D4.

**The verifier's correction. It wins over the first proposal below:**

One sentence of the trade-off is too strong: a read after a `break` out of `iter_lines` does not always raise. A small `Content-Length` body reads as `b""`, today and with the fix (see messages.stream-01).

**First proposal:**

Close when the body ends or fails, not when the loop is left. `close` and `__aexit__` still close an unfinished stream.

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

**Trade-offs and behavior changes:**

Without `async with`, a caller who breaks and keeps the stream object now holds the connection until `close()`, or until the stream is dropped. Measured on the pool: stream dropped after a bare break, the connection is released before and after the fix; stream kept, released before (`closed=True`, `[]`), held after (`closed=False`, one `ACTIVE` connection). The same holds when the caller's own loop body raises in a bare loop: `closed` was `True`, is now `False`. A test that asserts `transport.streams[0].closed` right after a bare break would now fail. Breaking out of `iter_lines` is unchanged: its own `finally` still closes, and a read after it still raises. No public signature changes. Time per chunk over 500,000 chunks is unchanged (463 and 485 ns before, 479 and 470 ns after). The alternative is to keep the behaviour and only say in `read` and the Notes that a stream can be looped over once. That leaves the misleading `TransportError`.

### Test

Passes with the fix, fails today.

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

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- reproduced over a socket on 3.12 and 3.14; with the fix the read gives 133 bytes and the suite passes

## messages.async_stream-02: Nothing checks that a failed or cancelled bare loop closes the stream

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/async_stream.py:58-62`. `AsyncStream.__aiter__`, lines 58-62
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `__aiter__` closed only after the last chunk, a network error or a cancel in a loop without `async with` would leave the connection held. The whole suite still passes with that change. messages.async_stream-01 rewrites these lines, so this test should guard it.

### Evidence

Mutation 3: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 58-62 | `__aiter__` closes only after the last chunk (no `finally`) | tests | survived | messages.async_stream-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/async_stream.py:57-63`:

```python
        """Yield each chunk, closing the response after the last."""
        try:
            async for chunk in self._chunks:
                yield chunk
        finally:
            await self.close()

```

### Context

- **Callers:** `AsyncStream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:73`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/awaited.py:63`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263` and 5 more places. Found by searching for the name.
- **Related findings:** messages.async_stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_twin.py`.

### Fix

Add the test below to `tests/`. No source change.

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

**Trade-offs and behavior changes:**

None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutation 3.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- mutation 3 passes the full `tests` folder and fails the proposed test

## messages.async_stream-03: Nothing checks that closing twice releases once

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/async_stream.py:91-95`. `AsyncStream.close`, lines 91-95
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says "Calling it twice is safe". The constructor is public, so a closer may not be safe to run twice. Removing the guard, or setting `closed` after the await (two tasks closing at once would both release), passes the whole suite.

### Evidence

Mutations 10 and 13: each 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 10 | 93 | `close` guard removed (`if True`) | tests | survived | messages.async_stream-03 |
| 13 | 94-95 | `closed` set after the closer is awaited | tests | survived | messages.async_stream-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/async_stream.py:90-96`:

```python

    async def close(self) -> None:
        """Release the connection. Calling it twice is safe."""
        if not self.closed:
            self.closed = True
            await self._closer()

```

### Context

- **Callers:** `AsyncStream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:73`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/awaited.py:63`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263` and 5 more places. Found by searching for the name.
- **Related findings:** messages.async_stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_twin.py`.

### Fix

Add the test below. No source change.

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

**Trade-offs and behavior changes:**

None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutations 10 and 13.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- mutations 10 and 13 pass the full `tests` folder and fail the proposed test

## messages.async_stream-04: Nothing checks that leaving the with block closes an unread stream

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/async_stream.py:100-106`. `AsyncStream.__aexit__`, lines 100-106
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`async with` is the form the docstring tells callers to use. If `__aexit__` stopped closing, a block left before any read would hold the connection. The suite still passes, because its early exits read a chunk first, and dropping the loop then closes the stream. After messages.async_stream-01, `__aexit__` is the only thing that closes after a break.

### Evidence

Mutation 15: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 15 | 106 | `__aexit__` does not close | tests | survived | messages.async_stream-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/async_stream.py:99-106`:

```python

    async def __aexit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()
```

### Context

- **Callers:** `AsyncStream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:73`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/awaited.py:63`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263` and 5 more places. Found by searching for the name.
- **Related findings:** messages.async_stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_twin.py`.

### Fix

Add the test below. No source change.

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

**Trade-offs and behavior changes:**

None. Checked: passes on today's module and on the copy with messages.async_stream-01; fails on mutation 15.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- mutation 15 passes the full `tests` folder and fails the proposed test

## messages.async_stream-05: A second awaited read after a failed read returns an empty body

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/async_stream.py:56-62`. `AsyncStream.__aiter__`, lines 56-62
- Files: `endpoint/src/endpoint/messages/async_stream.py`, `endpoint/tests/test_execution.py`
- Depends: messages.stream-02, messages.async_stream-01
- Status: open
- Question: none
- Note: none

### Problem

The same fault as messages.stream-02 in `AsyncStream`. After `read()` raises mid-body, the next `read()` returns `b""` as a success. messages.async_stream-01 as written does not change this.

### Evidence

```python
import asyncio
from endpoint import Response, TransportError
from endpoint.messages import AsyncStream

async def chunks():
    yield b"line00\n"
    raise TransportError("connection lost")

async def noop(): pass

async def main():
    stream = AsyncStream(Response(200), chunks(), noop)
    for _ in range(2):
        try:
            print((await stream.read()).content)
        except TransportError as exc:
            print("raises", exc)

asyncio.run(main())
```

Output on 3.12 and 3.14: `raises connection lost`, then `b''`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/async_stream.py:55-63`:

```python

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            async for chunk in self._chunks:
                yield chunk
        finally:
            await self.close()

```

### Context

- **Callers:** `AsyncStream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:73`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/awaited.py:63`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263` and 5 more places. Found by searching for the name.
- **Related findings:** messages.stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_twin.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.stream-01 before -02 and -E1. Take the combined code under messages.async_stream-05, which does not raise an old cancellation again.
- messages.stream-02 and messages.async_stream-05. Chosen: The combined code under -E1. Why: The simpler form raises an old cancellation again.

**The verifier's correction. It wins over the first proposal:**

`asyncio.wait_for(stream.read(), t)` that times out, then `read()` again, returns `b""` over `AsyncHTTPXTransport`. This fix adds to messages.stream-01, and needs it for cancellation. Re-raising a stored `CancelledError` or `KeyboardInterrupt` later would look like a new cancellation, so keep the error only for `Exception` and a `TransportError` for the rest. Tested with the whole batch: cancel then read raises instead of returning `b""`. The same body goes in `Stream.__iter__` without `async`/`await` (field `self._failure: Exception | None = None`, import `TransportError` from `endpoint.errors`):

```python
    if self._failure is not None:
        raise self._failure
    try:
        async for chunk in self._chunks:
            yield chunk
    except GeneratorExit:
        raise
    except Exception as exc:
        self._failure = exc
        await self.close()
        raise
    except BaseException:
        self._failure = TransportError(
            "the stream was interrupted before the body ended",
        )
        await self.close()
        raise
    await self.close()
```

### Test

See the correction or evidence above for the test, if one was written.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14; cancellation has the same fault, which a stored `Exception` alone misses

First reported as messages.stream-E1, from `messages.stream`.

## Considered

- A second `read()` returns an empty body. `read` returns what remains, and nothing remains. httpx would raise here, but no byte is lost.
- `iter_lines` closes in its own `finally` although `__aiter__` also closes. It is needed: an unknown charset fails before the loop starts, and a decode error leaves the `__aiter__` generator suspended. Mutation 8 is caught.
- `close` sets `closed` before awaiting the closer, so a failed close is not retried. This stops two tasks releasing at once. A cancel during `read()` on a real connection left the pool empty.
- `read` and `iter_lines` leave transport errors to the chunk iterator. The transports translate them there.
- `__aiter__` is typed `AsyncIterator`, not `AsyncGenerator`. Callers need only to loop.

Every mutation tried is in `../original/modules/messages.async_stream.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* A closer that raises inside `__aiter__` or `iter_lines` would replace the body error that was in flight. `raw.aclose` is not wrapped by `translate_errors`. To settle it, find a real fault that makes `httpx2.Response.aclose` raise.
