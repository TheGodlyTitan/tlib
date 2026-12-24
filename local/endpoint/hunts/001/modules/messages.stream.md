# Module: messages.stream

- Stage: verified
- File: endpoint/src/endpoint/messages/stream.py

## messages.stream-01: A read after a break returns an empty body with no error

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/messages/stream.py:55-58`, `endpoint/src/endpoint/messages/stream.py:84`. `Stream.__iter__`, lines 55-58. `read`, line 84.
- Files: `endpoint/src/endpoint/messages/stream.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- Note: none

### Problem

This is Elsewhere entry messages.async_stream-E1 (this fault), checked and confirmed. `yield from self._chunks` passes a `break` on to the transport's chunk generator and closes it. A later `read()` or loop finds a finished generator and returns `b""`, as if the body had ended. `next(iter(stream))` and a `break` out of `iter_lines` do the same. The caller silently loses the rest of the body. `read` promises "the whole remaining body", so peeking at the first chunk of a download (the GitHub example's `download`) and then reading is a plausible use. A test with `MockTransport` does not see it: after a plain break the mock gives the rest, because its chunks are a list iterator with no `close`.

### Evidence

Real `HTTPXTransport` against a loopback server that sends 140 bytes in 7-byte pieces. Same result on 3.12 and 3.14, chunked and with `Content-Length`.

```python
import socket, threading, time
from endpoint import HTTPXTransport, Request
from endpoint.messages import OpMethod

def serve(sock):
    while True:
        c, _ = sock.accept()
        def h(c):
            try:
                c.recv(65536)
                c.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\nTransfer-Encoding: chunked\r\n\r\n")
                for i in range(20):
                    c.sendall(b"7\r\nline%02d\n\r\n" % i); time.sleep(0.01)
                c.sendall(b"0\r\n\r\n")
            except OSError:
                pass
        threading.Thread(target=h, args=(c,), daemon=True).start()

s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen()
threading.Thread(target=serve, args=(s,), daemon=True).start()
with HTTPXTransport() as t:
    with t.stream(Request(OpMethod.GET, f"http://127.0.0.1:{s.getsockname()[1]}/")) as stream:
        for chunk in stream:
            break
        print(len(stream.read().content))
```

Output: `0`. With the fix it prints `133`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/stream.py:54-59`:

```python
        """Yield each chunk, closing the response after the last."""
        try:
            yield from self._chunks
        finally:
            self.close()

```

`endpoint/src/endpoint/messages/stream.py:83-85`:

```python
        """Return the response with the whole remaining body in it."""
        return replace(self.response, content=b"".join(self))

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.async_stream-E1, below.
- **Related findings:** messages.async_stream-01, messages.stream-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

**messages.async_stream-E1, seen from `messages.async_stream`: A blocking stream read after a break returns an empty body with no error**

`Stream.__iter__` uses `yield from self._chunks`. A `break` drops the generator, which closes the inner chunk generator too and then the response. A later `read()` or loop finds a finished generator. It returns `b""` as if the body had ended. The caller silently loses the rest of the body. The fix should match messages.async_stream-01: do not close on `GeneratorExit`, and do not delegate with `yield from`, because delegation closes the inner generator.

Verdict: confirmed -- reproduced; covered by messages.stream-01

Same loopback server as messages.async_stream-01 (140 bytes sent), with `HTTPXTransport`:

```python
with HTTPXTransport() as t:
    with t.stream(Request(OpMethod.GET, url)) as stream:
        for chunk in stream:
            break
        print(len(stream.read().content))
```

Output on 3.12 and 3.14: `0`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.stream-01 before -02 and -E1. Take the combined code under messages.async_stream-05, which does not raise an old cancellation again.
- testing.transport-01 depends on the stream changes of phase 4 and on D4.

**The verifier's correction. It wins over the first proposal below:**

With the fix, `read()` after a `break` out of `iter_lines`, or after `close()` on a partly read stream, does not always raise. With `Content-Length` and a 140-byte body it returns `b""` in both modes, as blocking code does today; a buffered chunked body returns the rest; a large body raises `TransportError`. So the silent empty read is gone for a plain `break`, not for a stream closed partway.

**First proposal:**

The same rule as messages.async_stream-01: close when the body ends or fails, not when the loop is left. Do not use `yield from`, since it closes the inner generator.

```python
    def __iter__(self) -> Iterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        try:
            for chunk in self._chunks:
                yield chunk
        except GeneratorExit:
            # A break: what is left can still be read.
            raise
        except BaseException:
            self.close()
            raise
        self.close()
```

and add to the class docstring:

```
    Notes
    -----
    Use the ``with`` form. Breaking out of a bare ``for`` leaves the
    connection open until the stream is closed or collected.
```

  Tested alone on a copy (code, without the docstring note): 1603 passed, 1 skipped on 3.14; 1601 passed, 3 skipped on 3.12; ruff and mypy pass. messages.stream-02 is not fixed by it.

**Trade-offs and behavior changes:**

- A bare loop left by `break`, or by an error in the loop body, no longer closes the stream. Measured with a pool of one connection: if the stream is dropped, the next request still works, before and after. If the stream object is kept, the next request worked before and raises `EndpointTimeoutError` after. `with` or `close()` releases it. `docs/guides/reliability.md` already names only reading to the end and `with`.
- `next(iter(stream))` no longer closes either.
- A `break` out of `iter_lines` still closes (its own `finally`). A `read()` after it now raises `TransportError` where it returned `b""` (on Windows the text is `[WinError 10038] ...`). With `MockTransport` it still returns `b""`.
- Unchanged in the script runs: read after `close()`, and a second read after a full read (`b""`).
- Time per chunk over 500,000 chunks: 18.1 to 19.9 ns on 3.14, 21.4 to 24.7 ns on 3.12.
- No signature changes.

### Test

Fails today, passes with the fix.

```python
def test_reading_after_a_break_gives_the_rest():
    with Stream(Response(200), (c for c in [b"a", b"b"]), lambda: None) as stream:
        for _ in stream:
            break
        assert not stream.closed
        assert stream.read().content == b"b"
```

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

revised -- bug reproduced over a socket on 3.12 and 3.14 and the fix works; the trade-off on reading a closed stream is wrong

## messages.stream-02: A second read after a failed read returns an empty body

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/stream.py:55-58`. `Stream.__iter__`, lines 55-58
- Files: `endpoint/src/endpoint/messages/stream.py`, `endpoint/tests/test_encoding.py`
- Depends: messages.stream-01
- Status: open
- Question: none
- Note: none

### Problem

When the connection drops mid-body, `read()` raises `TransportError`. The chunk generator is then finished, so calling `read()` again returns `b""` as a success. A caller that catches the error and reads again takes an empty body for the real one. No example does this.

### Evidence

Also seen with `HTTPXTransport` against a server that cuts a chunked body: first `TransportError`, then 0 bytes. Short form, same on 3.12 and 3.14:

```python
from endpoint import Response, Stream, TransportError

def chunks():
    yield b"line00\n"
    raise TransportError("connection lost")

stream = Stream(Response(200), chunks(), lambda: None)
for _ in range(2):
    try:
        print(stream.read().content)
    except TransportError as exc:
        print("raises", exc)
```

Output: `raises connection lost`, then `b''`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/stream.py:54-59`:

```python
        """Yield each chunk, closing the response after the last."""
        try:
            yield from self._chunks
        finally:
            self.close()

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Related findings:** messages.async_stream-05.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.stream-02 and messages.async_stream-05. Chosen: The combined code under -E1. Why: The simpler form raises an old cancellation again.

**The verifier's correction. It wins over the first proposal below:**

In the combined form keep the exception only for `Exception`, and a `TransportError` for other `BaseException`. Code under messages.async_stream-05.

**First proposal:**

Remember the failure and raise it again. Shown on the current code:

```python
        # in __init__
        self._failure: Exception | None = None

    def __iter__(self) -> Iterator[bytes]:
        """Yield each chunk, closing the response after the last."""
        if self._failure is not None:
            raise self._failure
        try:
            yield from self._chunks
        except Exception as exc:
            self._failure = exc
            raise
        finally:
            self.close()
```

  Tested alone: 1603 passed, 1 skipped on 3.14; 1601 passed, 3 skipped on 3.12; ruff and mypy pass. On top of messages.stream-01, set `self._failure = exc` in its `except BaseException as exc:` branch and type the field `BaseException | None`. Both together with all the new tests here: 1613 passed, 1 skipped on 3.14, mypy passes.

**Trade-offs and behavior changes:**

Code that reads again after a failure now gets the same error again, not `b""`. The stored exception keeps its traceback alive as long as the stream. Reads after success or after `close()` do not change (the code path only runs after an exception from the chunk source). One check per loop, none per chunk: 18.1 and 18.0 ns per chunk on 3.14, 21.4 and 21.5 on 3.12.

### Test

Fails today, passes with the fix.

```python
def test_a_read_that_failed_fails_again():
    def chunks():
        yield b"a"
        raise TransportError("lost")

    stream = Stream(Response(200), chunks(), lambda: None)
    for _ in range(2):
        with pytest.raises(TransportError):
            stream.read()
```

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

revised -- reproduced; the fix alone is right, but the way to combine it with -01 re-raises a stored `CancelledError` or `KeyboardInterrupt`

## messages.stream-03: Nothing checks that a failed loop closes the stream

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/stream.py:55-58`. `Stream.__iter__`, lines 55-58
- Files: `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `__iter__` closed only after the last chunk, a network error in a loop without `with` would hold the connection. messages.stream-01 rewrites these lines, so a test should guard them.

### Evidence

Mutation 3: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 55-58 | `__iter__` closes only after the last chunk | tests | survived | messages.stream-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/stream.py:54-59`:

```python
        """Yield each chunk, closing the response after the last."""
        try:
            yield from self._chunks
        finally:
            self.close()

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Related findings:** messages.stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Add the test below. No source change. `opened` is a helper also used by 04, 06 and 07.

```python
def opened(chunks, closed, kind="text/plain"):
    head = Response(200, {"content-type": kind})
    return Stream(head, chunks, lambda: closed.append(1))


def test_a_loop_that_fails_closes_the_stream():
    def chunks():
        yield b"a"
        raise TransportError("lost")

    closed = []
    with pytest.raises(TransportError):
        list(opened(chunks(), closed))
    assert closed == [1]
```

**Trade-offs and behavior changes:**

None. It passes on the unchanged module and fails on mutation 3.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

confirmed -- mutation passes the full `tests` folder and fails the proposed test, which also passes with the fixes

## messages.stream-04: Nothing checks that lines which cannot be read close the stream

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/stream.py:72-80`. `Stream.iter_lines`, lines 72-80
- Files: `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`iter_lines` needs its own `try/finally`: an unknown charset raises before any chunk is read, and a decoding error leaves the inner loop suspended. Removing it, or building `LineReader` before the `try`, passes the whole suite. A caller without `with` would then hold the connection.

### Evidence

Mutations 5 and 6: each 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 5 | 72-80 | `iter_lines` loses its `try/finally` | tests | survived | messages.stream-04 |
| 6 | 73 | `LineReader` built before the `try` | tests | survived | messages.stream-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/stream.py:71-81`:

```python
        """
        try:
            lines = LineReader(self.response.charset)
            for chunk in self:
                for line in lines.feed(chunk):
                    yield line
            for line in lines.feed(b"", final=True):
                yield line
        finally:
            self.close()

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Add the test below. No source change.

```python
@pytest.mark.parametrize("kind", ["text/plain", "text/plain; charset=nope"])
def test_lines_that_cannot_be_read_close_the_stream(kind):
    closed = []
    with pytest.raises(ResponseDecodingError):
        list(opened(iter([b"\xff\n", b"a"]), closed, kind).iter_lines())
    assert closed == [1]
```

**Trade-offs and behavior changes:**

None. Passes on the unchanged module, fails on mutations 5 and 6.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 5 and 6 pass the full `tests` folder and fail the proposed test

## messages.stream-05: Nothing checks that read() keeps the status and headers

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/stream.py:84`. `Stream.read`, line 84
- Files: `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`read()` says it returns "the response" with the body in it. A version that drops the headers, or `elapsed` and `cacheable`, passes the whole suite. A caller would lose the `ETag` or the content type of a download.

### Evidence

Mutations 12 and 13: each 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 12 | 84 | `read` drops headers | tests | survived | messages.stream-05 |
| 13 | 84 | `read` drops `request`, `elapsed`, `cacheable` and the rest | tests | survived | messages.stream-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/stream.py:83-85`:

```python
        """Return the response with the whole remaining body in it."""
        return replace(self.response, content=b"".join(self))

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Add the test below. No source change.

```python
def test_read_keeps_the_status_and_headers():
    head   = Response(201, {"etag": "v1"}, elapsed=0.5, cacheable=False)
    stream = Stream(head, iter([b"a", b"b"]), lambda: None)
    whole  = stream.read()
    assert (whole.status_code, whole.etag, whole.content) == (201, "v1", b"ab")
    assert (whole.elapsed, whole.cacheable) == (0.5, False)
```

**Trade-offs and behavior changes:**

None. Passes on the unchanged module, fails on mutations 12 and 13.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 12 and 13, redone with `dataclasses.replace`, pass the full `tests` folder and fail the proposed test

## messages.stream-06: Nothing checks that closing twice releases once

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/stream.py:86-90`. `Stream.close`, lines 86-90
- Files: `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says "Calling it twice is safe". The constructor is public, so a closer may not be safe to run twice. Removing the guard, or setting `closed` after the closer (a failing closer then runs again), passes the whole suite.

### Evidence

Mutations 14 and 15: each 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 14 | 88-90 | `close` runs the closer every time | tests | survived | messages.stream-06 |
| 15 | 89-90 | `closed` set after the closer | tests | survived | messages.stream-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/stream.py:85-91`:

```python

    def close(self) -> None:
        """Release the connection. Calling it twice is safe."""
        if not self.closed:
            self.closed = True
            self._closer()

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Add the tests below. No source change.

```python
def test_closing_twice_releases_once():
    closed = []
    stream = opened(iter([]), closed)
    stream.close()
    stream.close()
    assert closed == [1]


def test_a_closer_that_fails_is_not_run_again():
    calls = []

    def closer():
        calls.append(1)
        raise OSError("release failed")

    stream = Stream(Response(200), iter([]), closer)
    with pytest.raises(OSError):
        stream.close()
    stream.close()
    assert calls == [1]
```

**Trade-offs and behavior changes:**

None for the first. The second fixes in place that a failed release is not retried, which is what the code does today.

### Test

The tests above.

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 14 and 15 pass the full `tests` folder and fail the proposed tests

## messages.stream-07: Nothing checks what leaving the with block does

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/stream.py:95-101`. `Stream.__exit__`, lines 95-101
- Files: `endpoint/tests/test_encoding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`with` is how the docstring tells callers to use a stream. If `__exit__` stopped closing, or began to swallow errors, the suite still passes. Its early exits read a chunk first, and dropping that loop closes the stream anyway. After messages.stream-01, `__exit__` is the only thing that closes after a break.

### Evidence

Mutations 19 and 20: each 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 19 | 101 | `__exit__` does not close | tests | survived | messages.stream-07 |
| 20 | 101 | `__exit__` returns `True` | tests | survived | messages.stream-07 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/stream.py:94-101`:

```python

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Related findings:** messages.stream-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Add the tests below. No source change.

```python
def test_leaving_the_with_block_unread_closes_the_stream():
    closed = []
    with opened(iter([b"a"]), closed):
        pass
    assert closed == [1]


def test_the_with_block_does_not_swallow_an_error():
    with pytest.raises(KeyError):
        with opened(iter([]), []):
            raise KeyError("x")
```

**Trade-offs and behavior changes:**

None. Both pass on the unchanged module and fail on mutations 19 and 20.

### Test

The tests above.

The hunt named no test file. `endpoint/tests/test_encoding.py` is where tests of this code are now.

### Verified

confirmed -- mutations 19 and 20 pass the full `tests` folder and fail the proposed tests

## messages.stream-08: The public `closed` attribute is not documented

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/stream.py:28-31`. `Stream` class docstring, lines 28-31
- Files: `endpoint/src/endpoint/messages/stream.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`closed` is public and the tests rely on it, but `Attributes` lists only `response`. A caller cannot tell whether it is meant to be read. The docs standard says `Attributes` holds public attributes (`python-coding/references/docs.md`, "Attributes").

### Evidence

`closed` is set at line 49 and read by `tests/test_execution.py` (lines 628-663, 745), `tests/test_failures.py` line 62 and `tests/test_reliability.py` line 400, through `transport.streams`. `docs/guides/testing.md` line 33 tells users to check that each stream was closed.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/stream.py:27-32`:

```python

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.

```

### Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

### Fix

Under `response` in `Attributes`:

```
    closed : `bool`
        Whether the connection has been released.
```

  Tested alone: 1603 passed, 1 skipped on 3.14; ruff and mypy pass.

**Trade-offs and behavior changes:**

None. Docstring only. It does make `closed` a stated part of the public API.

### Test

None possible beyond review.

### Verified

confirmed -- `closed` is public, read by tests and the testing guide, and not under `Attributes`

## Considered

- A `break` out of `iter_lines` closes the stream, unlike a `break` over chunks after messages.stream-01. `tests/test_lines.py` asks for it (`test_a_line_arrives_before_the_body_ends_and_leaving_closes_it`), and part of a line may already be buffered, so the rest could not be read correctly.
- `read()` after a full read returns `b""`. "The whole remaining body" is then empty.
- `close` sets `closed` before calling the closer, so a failing release is not run twice.
- `Stream` and `AsyncStream` repeat each other. Declarations and streams come in pairs by design (`docs/architecture.md` line 42).
- `response` keeps an empty `content`; the docstring says so.

Every mutation tried is in `../original/modules/messages.stream.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* The `read()` after an `iter_lines` break, with messages.stream-01 applied, raised on Windows. On Linux the error from reading a closed socket may differ. Running the Evidence script with `iter_lines` on Linux would settle it.
* Calling `close()` from another thread while a loop is reading was not tried. A test with two threads against a slow server would settle it.
