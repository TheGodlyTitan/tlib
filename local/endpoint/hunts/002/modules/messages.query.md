# Module: messages.query

- Stage: verified
- File: endpoint/src/endpoint/messages/query.py

## messages.query-01: Query parameters or a form body that contain themselves raise a raw `RecursionError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/query.py:131-134`, `flatten_pairs`; `endpoint/src/endpoint/messages/query.py:165-185`, `read_iterators`
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_encoding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A user passes a mapping that by mistake contains itself, or one about 1,000 levels deep. As a JSON body it is refused with a clear Endpoint error. As query parameters or a deep form body it raises Python's own error.

- **Actual:** `RecursionError`, which `except EndpointError` misses.
- **Expected:** `RequestValidationError` for parameters and `RequestEncodingError` for a body. `flatten_pairs` promises an error "if something in `value` has no text form", and every adapter already turns `RecursionError` into `RequestEncodingError`.
- **Who meets it:** Only a caller with a mistake in their own data. It fails visibly, so low.

### Evidence

```python
from endpoint import Client, EndpointError, FormCodec, RequestOptions
from endpoint.testing import MockTransport, Route

def api(**settings):
    routes = [Route.json("GET", "/x", {}), Route.json("POST", "/x", {})]
    return Client("https://a.test", transport=MockTransport(routes), **settings)

ring = {}
ring["self"] = ring
deep = 1
for _ in range(1200): deep = [deep]
FORM = "application/x-www-form-urlencoded"

for label, call in {
    "form body, 1200 deep": lambda: api().request("POST", "/x", dict, body={"a": deep}, media_type=FORM),
    "form body, holds itself": lambda: api().request("POST", "/x", dict, body=ring, media_type=FORM),
    "FormCodec, holds itself": lambda: FormCodec().encode(ring),
    "params=, holds itself": lambda: api().request("GET", "/x", dict, params=ring),
    "RequestOptions(params=)": lambda: RequestOptions(params=ring),
    "Client(params=)": lambda: api(params=ring),
}.items():
    try: call()
    except Exception as exc: print(f"{label:24}", type(exc).__name__, "| EndpointError:", isinstance(exc, EndpointError))
```

```text
form body, 1200 deep     RecursionError | EndpointError: False
form body, holds itself  RequestEncodingError | EndpointError: True
FormCodec, holds itself  RecursionError | EndpointError: False
params=, holds itself    RecursionError | EndpointError: False
RequestOptions(params=)  RecursionError | EndpointError: False
Client(params=)          RecursionError | EndpointError: False
```

The same on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0. 900 levels work. On 3.12, 3,000 levels in a form body are refused by the adapter, properly.

### Cause

`flatten_pairs` and `read_iterators` call themselves once for each level, with nothing to stop them. The adapter writes a form body to JSON first and can go deeper than Python's 1,000 frames, so a body between the two limits gets through to `flatten_pairs`.

### Context

- **Known as U-43**, its form and `params` parts. The rest is under Minor.
- **Callers:** `encode_query` (from `endpoint/src/endpoint/engine/requests.py:191` and `endpoint/src/endpoint/operations/arguments.py:164` and `:179`), `encode_params` (`endpoint/src/endpoint/engine/requests.py:133`, `endpoint/src/endpoint/clients/base.py:201`), `FormCodec.encode`, and `read_iterators` in `endpoint/src/endpoint/messages/options.py:93` and `endpoint/src/endpoint/engine/requests.py:128`.
- **Same fault elsewhere:** None in the async form, which shares this code. A multipart body refuses a list inside a list.
- **Must keep working:** `read_iterators` returns the same object where nothing changed, and `build_call` relies on that. The callers already turn `RequestValidationError` into their own error: `FormCodec.encode` into `RequestEncodingError`, the client into `ConfigurationError`.
- **Useful:** Hunt 001 fixed the same thing in adapters.dictionary-02, adapters.stdlib-02 and adapters.pydantic-06.

### Fix

Turn the error into `RequestValidationError` in the two functions that recurse, so that every caller is covered. The recursion of `read_iterators` moves to a helper. Do not put the name in the message: at that depth it is thousands of characters.

```python
TOO_DEEP = "a value is nested too deeply, or holds itself"

# at the end of flatten_pairs
    try:
        return [
            pair for key, item in children
            for pair in flatten_pairs(key, item, render)
        ]
    except RecursionError as exc:
        raise RequestValidationError(TOO_DEEP) from exc


def read_iterators(value: object) -> object:
    try:
        return replace_iterators(value)
    except RecursionError as exc:
        raise RequestValidationError(TOO_DEEP) from exc

# replace_iterators is today's body of read_iterators, calling itself
```

- **Tried:** Yes: all six lines print `EndpointError: True`. The full suite passes on 3.12 and 3.14 with this, this area's other fixes and messages.options-01 applied together; ruff, mypy and pyright are clean.
- **Behavior changes:** The error's class.
- **Trade-offs:** `read_iterators` takes one more frame, so it reaches 994 levels where it reached 995; `flatten_pairs` stays at 994. As today, the depth that works is less where the caller's own stack is deep (492 under 500 frames). Speed is the same.
- **Rejected:** A fixed limit on depth, which would not depend on the caller's stack: one low enough to be safe under a deep stack would refuse input that works today.

### Test

In `endpoint/tests/test_encoding.py`: a mapping that holds itself, given to `RequestOptions(params=)` and to `params=` of a call, raises `RequestValidationError`; given to `FormCodec().encode` it raises `RequestEncodingError`. Run: it fails today and passes with the fix.

### Verified

Reproduced on 3.12 and 3.14, and on 3.12 with httpx2 2.0.0; all six lines give an Endpoint error with the fix. 86 depths from 700 to 1,294 gave no raw error, so none escapes while the error itself is being built. A mapping that holds itself three times is refused in milliseconds. Corrected the Trade-offs.

## messages.query-02: A number of over 4,300 digits in a query, path or form raises a raw `ValueError`

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/query.py:261`, `query_scalar`
- Files: `endpoint/src/endpoint/messages/query.py`, `endpoint/tests/test_properties.py`
- Depends: none
- After: messages.query-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller passes `10 ** 5000` as a parameter.

- **Actual:** a raw `ValueError` from Python.
- **Expected:** `RequestValidationError`, or `RequestEncodingError` from a codec, as for any value with no text form.
- **Who meets it:** nobody: no API takes such a number. The suite records it as a known fault.

### Evidence

```python
from endpoint import Client, FormCodec
from endpoint.testing import MockTransport

api = Client("https://h.test", transport=MockTransport())
for label, call in {
    "query": lambda: api.request("GET", "/x", None, params={"n": 10 ** 5000}),
    "path": lambda: api.request("GET", "/{n}", None, path_params={"n": 10 ** 5000}),
    "form": lambda: FormCodec().encode({"n": 10 ** 5000}),
}.items():
    try: call()
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
query -> ValueError
path -> ValueError
form -> ValueError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`str(value)` in `query_scalar` is where every scalar becomes text, and Python refuses to write so many digits.

### Context

- **Callers:** `messages/segments.py:48`, `engine/parts.py:48`, `params/base.py:60`, `codecs/csv_codec.py:30` and `messages/query.py:236`
- **Same fault elsewhere:** all of them go through this function. A `Fraction` with such numbers fails at its last line, which is the same `str(value)`
- **Must keep working:** every ordinary number is written as today
- **Useful:** none

### Fix

Let both kinds of value reach one `str(value)`, and raise the function's own error there. Python's text does not hold the number.

```python
    kind = type(value)
    if not isinstance(value, (str, int, float)) and (
            ...):  # the three tests of today
        raise RequestValidationError(...)  # as today
    try:
        return str(value)
    except ValueError as exc:  # Python writes at most 4,300 digits.
        raise RequestValidationError(
            f"a value of type {kind.__name__} has no text form: {exc}",
        ) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only, also where the `__str__` of a caller's own class raises `ValueError`
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_properties.py`, move the `FormCodec` and `PathTemplate` cases out of `test_a_value_that_still_escapes`, whose strict expected failures would fail the suite, into a test that expects each error. Add a `Fraction` of `10 ** 5000`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- A `Fraction` of such numbers also raised a raw `ValueError`, from the last line of the function, which the first fix did not reach. Rewrote it to cover both lines, and tried it: a `Fraction` gives `RequestValidationError` too. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

## Checked

- Every problem looked at here became a finding or proved wrong.
