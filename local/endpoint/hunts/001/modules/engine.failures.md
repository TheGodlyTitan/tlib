# Module: engine.failures

- Stage: verified
- File: endpoint/src/endpoint/engine/failures.py

## engine.failures-01: A rejected response can no longer be copied or pickled

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/failures.py:49`. `with_decoder`, line 49
- Files: `endpoint/src/endpoint/engine/failures.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`error.response` holds `partial(decode_error, runtime)`, and the runtime now holds the renewal lock. `copy.deepcopy` and `pickle.dumps` of it raise, on a mock transport since commit b8d7a13, and on `HTTPXTransport` before that too. The exception itself still pickles. The response also carries the whole runtime, credentials included.

### Evidence

```python
import copy
from endpoint import Client, NotFoundError
from endpoint.testing import MockTransport, Route

class Api(Client): HOST = "https://api.test"
try: Api(transport=MockTransport([Route("GET", "/x", 404)])).request("GET", "/x", dict)
except NotFoundError as e: copy.deepcopy(e.response)
```
```
TypeError: cannot pickle '_thread.lock' object
```
The same script on `b8d7a13~1` succeeds.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/failures.py:48-50`:

```python
    error          = response_error(readable, rules, base, expected)
    error._explain = partial(read_message, runtime, readable)
    return error
```

### Context

- **Callers:** `with_decoder` is used at `endpoint/src/endpoint/engine/attempts.py:91`, `endpoint/src/endpoint/engine/failures.py:46`. Found by searching for the name.

### Fix

Bind only what decoding needs.
```python
def with_decoder(runtime: Runtime, response: Response) -> Response:
    return replace(response, _decode=partial(decode_error, dict(runtime.codecs)))


def decode_error(
    codecs:   Mapping[str, Codec],
    response: Response,
) -> Any:
    ...
    codec = find_codec(codecs, response.media_type)
```
`Codec` is imported under `TYPE_CHECKING` from `endpoint.codecs`. Tested: full suite, ruff, mypy pass; copy and pickle work on both the mock and `HTTPXTransport`.

**Trade-offs and behavior changes:**

`decode_error` changes its first parameter (not exported from `endpoint`, one caller). A custom codec that cannot be pickled still stops pickling. One small dict copy per rejected response.

### Test

`copy.deepcopy(error.response).error_body` for a 404.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- `deepcopy` and `pickle` of `error.response` raise on 3.12 and 3.14, for both transports. I-009 is not undone: it covers the exception, which still copies and pickles. The `dict(...)` copy is optional, since a client's codec map is already a plain dictionary; without it `tests` and `examples` pass too

## engine.failures-02: Error bodies read by a codec are only half tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/failures.py:65`, `endpoint/src/endpoint/engine/failures.py:71`, `endpoint/src/endpoint/engine/failures.py:86-87`. `decode_error` lines 65, 71; `read_message` lines 86-87
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three behaviours can break with no test failing: an empty body reaching a codec (CSV gives `[]`, not `None`), the response's charset not reaching the codec, and `error_message` being called with `None`.

### Evidence

Mutations 5, 6 and 8 below pass all 1603 tests.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 5 | 65 | an empty body goes to the codec | tests (all) | survived | failures-02 |
| 6 | 71 | codec gets no charset | tests (all) | survived | failures-02 |
| 8 | 86 | `error_message` called with `None` | tests (all) | survived | failures-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/failures.py:64-66`:

```python
    body = response.json_or_none()
    if body is not None or response.is_empty:
        return body
```

`endpoint/src/endpoint/engine/failures.py:70-72`:

```python
    try:
        return codec.decode(response.content, response.charset)
    except Exception as exc:
```

`endpoint/src/endpoint/engine/failures.py:85-88`:

```python
    body = response.error_body
    if body is None:
        return None
    try:
```

### Context

- **Callers:** `decode_error` is used at `endpoint/src/endpoint/engine/failures.py:55`; `read_message` is used at `endpoint/src/endpoint/engine/failures.py:49`. Found by searching for the name.

### Fix

```python
@pytest.mark.parametrize("media, content, body", [
    ("text/csv", b"", None),
    ("text/csv; charset=latin-1", "a\n\xe9\n".encode("latin-1"), [{"a": "\xe9"}]),
])
def test_an_error_body_read_by_a_codec(mode, media, content, body):
    route   = Route("GET", "/x", 404, content, {"Content-Type": media})
    library = mode.library(mode.mock(route), {})
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    assert caught.value.body == body

def test_an_empty_error_body_is_not_explained(mode):
    seen    = []
    library = mode.library(
        mode.mock(Route("GET", "/x", 404)), {},
        error_message=staticmethod(seen.append),
    )
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.request("GET", "/x", dict))
    assert str(caught.value) and seen == []
```
Pass on the snapshot; each mutant fails.

**Trade-offs and behavior changes:**

None: new tests only; full suite and ruff pass with them.

### Test

The ones above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- all three mutants pass the full suite on 3.14, and the proposed tests fail on each

## Considered

- `error._explain` sets a private attribute of another package. It is the one place that builds the error.
- `status_failure` and `open_attempts` both attach the decoder. Both need it (recorded under "Watch out").

Every mutation tried is in `../original/modules/engine.failures.md`.

## Minor

- none

## Unproven

- none
