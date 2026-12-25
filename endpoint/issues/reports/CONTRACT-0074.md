---
id: CONTRACT-0074
title: "A time limit that is an enormous number or a deeply nested list fails with a raw Python error"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/options.py:86"
symbol: "RequestOptions.__post_init__"
files:
  - "src/endpoint/messages/options.py"
  - "src/endpoint/clients/checks.py"
  - "src/endpoint/clients/base.py"
  - "tests/test_core.py"
  - "tests/test_client.py"
depends: []
after:
  - "BUG-0151"
known_as:
  - "HUNT-002/messages.options-03"
question: ""
answer: ""
note: "Keep `timeout=10**400` working: the test of messages.options-02 asks for it."
commits:
  - "8ba910b45ccd5a6b8949a61f2d6c9cc60cc77d35"
  - "eff1bc1b3c7924c8001586f463a6bfa3a85350bc"
duplicate_of: ""
---

## Problem

A caller gives a timeout or deadline no clock can use.

- **Actual:** a raw `ValueError`, `RecursionError` or `OverflowError`.
- **Expected:** `RequestValidationError` for an option and `ConfigurationError` for a client setting, which `Raises` names in both places. A huge deadline is no limit, as `math.inf` is.
- **Who meets it:** nobody realistic: the number needs more than 308 digits. It fails visibly.

## Evidence

```python
from endpoint import Client, RequestOptions, Response
from endpoint.testing import MockTransport

def send(**settings):
    wire = MockTransport(fallback=lambda request: Response(200, {}, b"", request))
    Client("https://h.test", transport=wire, **settings).request("GET", "/x", None)

deep = []
for _ in range(100_000): deep = [deep]

for label, call in {
    "RequestOptions(timeout=-10**5000)": lambda: RequestOptions(timeout=-10**5000),
    "RequestOptions(timeout=<deep list>)": lambda: RequestOptions(timeout=deep),
    "Client(timeout=-10**5000)": lambda: Client("https://h.test", timeout=-10**5000),
    "Client(deadline=10**400), one call": lambda: send(deadline=10**400),
}.items():
    try: call()
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
RequestOptions(timeout=-10**5000) -> ValueError
RequestOptions(timeout=<deep list>) -> RecursionError
Client(timeout=-10**5000) -> ValueError
Client(deadline=10**400), one call -> OverflowError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

Two faults. The refusal prints the value with `!r`, and Python will not write an `int` of over 4,300 digits or a list 100,000 deep. And an `int` too large for a `float` passes as a positive number, then fails at `started + call.deadline` (`engine/attempts.py:65`).

## Context

- **Callers:** `check_seconds` at `clients/base.py:157` and `:158`; `read_seconds` for each option
- **Same fault elsewhere:** `RetryBudget(capacity=-10**5000)` and `RetryPolicy(base_delay=10**400)` raise `OverflowError` from `isfinite`. This fix does not reach them.
- **Must keep working:** `timeout=-1` still shows `-1`; a spent deadline is still accepted; `math.inf` still works
- **Useful:** `reprlib.repr` shortens a list. On 3.12 it cannot shorten the number, so the number needs its own message.

Legacy HUNT-002/messages.options-03 · local/endpoint/hunts/002/findings.md:122 · local/endpoint/hunts/002/modules/messages.options.md:207

`endpoint/src/endpoint/messages/options.py:86`, `RequestOptions.__post_init__`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-43 · remaining.md:240 · **U-43**, `messages.query`: A very deeply nested form body (about 1,000 levels or more) still raises a bare `RecursionError` from `flatten_pairs` instead of a `RequestEncodingError`. A list 100,000 levels deep does the same in `RequestOptions` (`params`, `timeout`) and in `PydanticAdapter.convert` to an enum. From adapters.stdlib-02. **Retested.**

HUNT-001/U-70 · remaining.md:249 · **U-70**, `messages.options`: `RequestOptions(timeout=10**400)` is accepted and raises a raw `OverflowError` on a real transport; `deadline=10**400` does so on the mock too. From messages.options-01. **Retested.**

## Fix

Read a whole number no `float` holds as infinity, and print a refused value with `reprlib.repr`. `check_seconds` does the same and returns the number, which `clients/base.py` then keeps.

```python
    # read_seconds, and the same in check_seconds
    if isinstance(value, (int, float)):
        try:
            float(value)
        except OverflowError:
            # A whole number no float holds, and no clock needs.
            return math.inf if value > 0 else -math.inf
        return value

    # both refusals; -10 ** 5000 is shown as -inf
    shown = seconds if math.isinf(seconds) else reprlib.repr(given)

    # clients/base.py
    timeout  = check_seconds("timeout", timeout)
    deadline = check_seconds("deadline", deadline)
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of these errors, a number too large for a `float` is no limit, and a long wrong value is shown shortened
- **Trade-offs:** none
- **Rejected:** refusing a number that is too large: messages.options-02 makes such a timeout work as no limit

## Test

In `endpoint/tests/test_core.py` and `test_client.py`: the first three values of the script raise the documented error, and `deadline=10**400` works for a client and for one call.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- The first fix refused a number too large for a `float`. That contradicts messages.options-02, whose fix and test make `timeout=10**400` work as no limit, and it would refuse a timeout the mock transport accepts today. Rewrote it: such a number is now read as infinity, so both findings can be fixed.
- Tried it together with the fix of messages.options-02: the first three lines give the documented error, `deadline=10**400` works for a client and for one call, and `deadline=-10**400` raises `DeadlineExceededError`. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Ran the case Context had left open: `RetryBudget(capacity=-10**5000)` and `RetryPolicy(base_delay=10**400)` raise `OverflowError`.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. The first commit missed a value whose sign cannot be read. A Fraction too large for a float is no limit, as math.inf is. Integrated baseline at 23987ad0d6e5d9353b1373006a40513c0f72a40e: 3954 passed, 22 skipped on 3.12.10; 3975 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
