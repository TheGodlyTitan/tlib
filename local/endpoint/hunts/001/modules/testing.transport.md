# Module: testing.transport

- Stage: verified
- File: endpoint/src/endpoint/testing/transport.py

## testing.transport-01: A closed mock stream can still be read

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/transport.py:44-57`, `endpoint/src/endpoint/testing/async_transport.py:45-62`. `MockTransport.stream`, lines 44-57; `AsyncMockTransport.stream`, lines 45-62 (`testing/async_transport.py`)
- Files: `endpoint/src/endpoint/testing/transport.py`, `endpoint/src/endpoint/testing/async_transport.py`, `endpoint/tests/test_execution.py`
- Depends: messages.stream-01, messages.async_stream-01
- Status: open
- Question: Should `break` leave a stream open, so the rest can be read? Should a read after closing partway always raise? Recommended: Yes to the first: the connection then stays in use until `close()` or the end of the `with` block. Leave the second as it is, since nobody has written a fix.
- Note: none

### Problem

From messages.async_stream-E2 (this fault), confirmed for both modes. Code that reads after `close()` passes on the mock and raises `TransportError` on a real transport.

### Evidence

3000-byte body, loopback server.
```
close then read   mock -> 3000     real !! TransportError ... the stream has been closed
async close,read  mock -> 3000     real !! TransportError
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/transport.py:43-58`:

```python

    def stream(self, request: Request) -> Stream:
        """Return the canned response as an open stream.

        Every one is kept in `streams`, so a test can assert it was
        closed.
        """
        full   = self.resolve(request)
        opened = Stream(
            replace(full, content=b""),
            iter(chunk_body(full.content)),
            lambda: None,
        )
        self.streams.append(opened)
        return opened

```

`endpoint/src/endpoint/testing/async_transport.py:44-63`:

```python

    async def stream(self, request: Request) -> AsyncStream:
        """Return the canned response as an open stream.

        Every one is kept in `streams`, so a test can assert it was
        closed.
        """
        full = self.resolve(request)

        async def chunks() -> AsyncIterator[bytes]:
            for chunk in chunk_body(full.content):
                yield chunk

        async def closer() -> None:
            return None

        opened = AsyncStream(replace(full, content=b""), chunks(), closer)
        self.streams.append(opened)
        return opened

```

### Context

- **Callers:** `MockTransport` is used at `endpoint/src/endpoint/testing/manifest.py:82`; `AsyncMockTransport` is used at `endpoint/src/endpoint/testing/manifest.py:81`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.async_stream-E2, below.
- **Related findings:** messages.async_stream-05.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_core.py`.

**messages.async_stream-E2, seen from `messages.async_stream`: A closed mock stream can still be read**

The mock closer does nothing and the mock chunks ignore it. A test of code that reads after `close()` passes, and the same code raises with a real transport.

Verdict: confirmed -- reproduced; testing.transport-01 covers it for a stream closed before it is read

Verifier's note: testing.transport-01 checks `closed` only when the chunk generator starts. A mock stream read in part and then closed still gives the rest (198976 of 200000 bytes with its fix and the stream fixes applied). Check `opened.closed` before each chunk to close that gap. Its fix passes `tests` and `examples` with this batch.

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

### Fix

**Decided when all findings were combined. This wins over the rest:**

- testing.transport-01 depends on the stream changes of phase 4 and on D4.

**The verifier's correction. It wins over the first proposal below:**

Check before the first and before each chunk, in both modules (the async one is the same inside `async def chunks`):
```python
def chunks() -> Iterator[bytes]:
    if opened.closed:
        raise TransportError(f"{request} failed: the stream is closed")
    for chunk in chunk_body(full.content):
        if opened.closed:
            raise TransportError(
                f"{request} failed: the stream is closed",
            )
        yield chunk
```
Tested with messages.stream-01/-02, messages.async_stream-01 and messages.async_stream-05 applied: full suite passes on 3.14 and 3.12. A full read, a second read after it, and a body that fits one chunk behave as the real transport does. A larger body read in part and closed raises; the real transport raises for a large body but returns `b""` for a 3000-byte one, so the mock is stricter there (that is messages.stream-01's Decision). Add a test for each mode:
```python
opened = transport.stream(Request("GET", "https://h.test/x"))   # content=b"x" * 3000
for _ in opened:
    break
opened.close()
with pytest.raises(TransportError):
    opened.read()
```

**First proposal:**

Give the chunks a generator that refuses once closed, in both modules. Import `TransportError`.

```python
# transport.py
def chunks() -> Iterator[bytes]:
    if opened.closed:
        raise TransportError(f"{request} failed: the stream is closed")
    yield from chunk_body(full.content)

opened = Stream(replace(full, content=b""), chunks(), lambda: None)

# async_transport.py, first lines of the existing chunks()
    if opened.closed:
        raise TransportError(f"{request} failed: the stream is closed")
```

**Trade-offs and behavior changes:**

A test that reads a closed stream now fails. A second difference: after a `break`, the blocking mock's `read()` now returns `b""` instead of the unread rest, which is what the real transport does today (`Stream.__iter__` closes the generator). messages.stream's fix for messages.async_stream-E1 (now messages.stream-01) would change both together. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_a_closed_mock_stream_cannot_be_read():
    transport = MockTransport([Route("GET", "/x", content=b"abc")])
    opened    = transport.stream(Request("GET", "https://h.test/x"))
    opened.close()
    with pytest.raises(TransportError):
        opened.read()


def test_a_closed_awaited_mock_stream_cannot_be_read():
    async def go():
        transport = AsyncMockTransport([Route("GET", "/x", content=b"abc")])
        opened = await transport.stream(Request("GET", "https://h.test/x"))
        await opened.close()
        with pytest.raises(TransportError):
            await opened.read()

    asyncio.run(go())
```

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- real in both modes, but checking `closed` only when the generator starts leaves a partly read, closed stream readable (1976 of 3000 bytes, 198976 of 200000)

## testing.transport-02: Nothing checks that a mock stream's head has no body

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/testing/transport.py:52`, `endpoint/src/endpoint/testing/async_transport.py:60`. `MockTransport.stream` line 52; `AsyncMockTransport.stream` line 60
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Stream.response.content` is documented as empty. The mocks could hand the whole body over there, and code reading it would pass in tests and get `b""` in production.

### Evidence

Mutation 1 below and mutation 1 of testing.async_transport survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 52 | `replace(full, content=b"")` to `full` | related, then full `tests` | survived | testing.transport-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/testing/transport.py:51-53`:

```python
        opened = Stream(
            replace(full, content=b""),
            iter(chunk_body(full.content)),
```

`endpoint/src/endpoint/testing/async_transport.py:59-61`:

```python

        opened = AsyncStream(replace(full, content=b""), chunks(), closer)
        self.streams.append(opened)
```

### Context

- **Callers:** `MockTransport` is used at `endpoint/src/endpoint/testing/manifest.py:82`; `AsyncMockTransport` is used at `endpoint/src/endpoint/testing/manifest.py:81`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_core.py`.

### Fix

Add the test. It fails for both mutants and passes on the source.

```python
def test_a_mock_streams_head_has_no_body(mode):
    transport = mode.transport([Route("GET", "/x", content=b"abc")])
    stream    = mode.run(
        lambda: transport.stream(Request("GET", "https://h.test/x")),
    )
    assert stream.response.content == b""
```

**Trade-offs and behavior changes:**

None: a test only; ran it on the unchanged source.

### Test

The one above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- both mutations pass the full suite and fail the proposed test in their mode

## Considered

- After a `break`, `read()` differs between the mocks and the real transports today. The blocking case goes away with testing.transport-01. The awaited mock still returns the rest where the real one does not; the fault is in `AsyncStream.__aiter__` (messages.async_stream-01), and fixing it there makes the two agree.
- The mock cannot fail in the middle of a body. That is a missing feature, not a wrong answer.
- `close` does nothing: see testing.router, Considered and kept.

Every mutation tried is in `../original/modules/testing.transport.md`.

## Minor

- none

## Unproven

- none
