# testing.transport
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

## testing.transport-01: A closed mock stream can still be read
- Verdict:   revised -- real in both modes, but checking `closed` only when the generator starts leaves a partly read, closed stream readable (1976 of 3000 bytes, 198976 of 200000)
- Final severity: low
- Correction: Check before the first and before each chunk, in both modules (the async one is the same inside `async def chunks`):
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
  Tested with messages.stream-01/-02, messages.async_stream-01 and messages.stream-E1 applied: full suite passes on 3.14 and 3.12. A full read, a second read after it, and a body that fits one chunk behave as the real transport does. A larger body read in part and closed raises; the real transport raises for a large body but returns `b""` for a 3000-byte one, so the mock is stricter there (that is messages.stream-01's Decision). Add a test for each mode:
      ```python
      opened = transport.stream(Request("GET", "https://h.test/x"))   # content=b"x" * 3000
      for _ in opened:
          break
      opened.close()
      with pytest.raises(TransportError):
          opened.read()
      ```
- Where:     `MockTransport.stream`, lines 44-57; `AsyncMockTransport.stream`, lines 45-62 (`testing/async_transport.py`)
- Type:      bug
- Severity:  low
- Problem:   From messages.async_stream-E2, confirmed for both modes. Code that reads after `close()` passes on the mock and raises `TransportError` on a real transport.
- Evidence:  3000-byte body, loopback server.
```
close then read   mock -> 3000     real !! TransportError ... the stream has been closed
async close,read  mock -> 3000     real !! TransportError
```
- Fix:       Give the chunks a generator that refuses once closed, in both modules. Import `TransportError`.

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
- Trade-off: A test that reads a closed stream now fails. A second difference: after a `break`, the blocking mock's `read()` now returns `b""` instead of the unread rest, which is what the real transport does today (`Stream.__iter__` closes the generator). messages.stream's fix for messages.async_stream-E1 would change both together. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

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

## testing.transport-02: Nothing checks that a mock stream's head has no body
- Verdict:   confirmed -- both mutations pass the full suite and fail the proposed test in their mode
- Final severity: low
- Where:     `MockTransport.stream` line 52; `AsyncMockTransport.stream` line 60
- Type:      test
- Severity:  low
- Problem:   `Stream.response.content` is documented as empty. The mocks could hand the whole body over there, and code reading it would pass in tests and get `b""` in production.
- Evidence:  Mutation 1 below and mutation 1 of testing.async_transport survive the full `tests` folder.
- Fix:       Add the test. It fails for both mutants and passes on the source.

```python
def test_a_mock_streams_head_has_no_body(mode):
    transport = mode.transport([Route("GET", "/x", content=b"abc")])
    stream    = mode.run(
        lambda: transport.stream(Request("GET", "https://h.test/x")),
    )
    assert stream.response.content == b""
```
- Trade-off: None: a test only; ran it on the unchanged source.
- Test:      The one above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 52 | `replace(full, content=b"")` to `full` | related, then full `tests` | survived | testing.transport-02 |
| 2 | 56 | `self.streams.append(opened)` to `pass` | related | caught |  |
| 3 | 42 | `return self.resolve(request)` to `return replace(self.resolve(request), content=b"")` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- After a `break`, `read()` differs between the mocks and the real transports today. The blocking case goes away with testing.transport-01. The awaited mock still returns the rest where the real one does not; the fault is in `AsyncStream.__aiter__` (messages.async_stream-01), and fixing it there makes the two agree.
- The mock cannot fail in the middle of a body. That is a missing feature, not a wrong answer.
- `close` does nothing: see testing.router, Considered and kept.

## Unproven
None.
