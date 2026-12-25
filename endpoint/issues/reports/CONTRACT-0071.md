---
id: CONTRACT-0071
title: "A client refuses a `Fraction` or `Decimal` time limit that a single call accepts"
type: contract
severity: low
status: fixed
where: "src/endpoint/clients/checks.py:148-162"
symbol: "check_seconds"
files:
  - "src/endpoint/clients/checks.py"
  - "src/endpoint/clients/base.py"
  - "src/endpoint/messages/options.py"
  - "src/endpoint/messages/__init__.py"
  - "tests/test_settings.py"
depends: []
after: []
known_as:
  - "HUNT-002/clients.checks-01"
question: ""
answer: ""
note: ""
commits:
  - "54b100977c8b2a441f2415d76b3dbf9f10a94db7"
duplicate_of: ""
---

## Problem

`RequestOptions(timeout=Fraction(5, 2))` works, and `Client(timeout=Fraction(5, 2))` is refused. The error says the value must be a positive number, which it is.

- **Actual:** `ConfigurationError: timeout= must be a positive number of seconds, got Fraction(5, 2)`.
- **Expected:** The same answer in both places, since a client's limit is the default for the call's.
- **Who meets it:** Someone who computes a limit with `Fraction`, `Decimal` or numpy integers and sets it on the client. The annotation says `float`, and it fails at once with a clear value: low.

## Evidence

```python
from decimal import Decimal
from fractions import Fraction
from endpoint import Client, EndpointError, RequestOptions

for name in ("timeout", "deadline"):
    for value in (Fraction(5, 2), Decimal("2.5")):
        for make in (lambda **o: RequestOptions(**o), lambda **o: Client("https://a.test", **o)):
            try: print(type(make(**{name: value})).__name__, name, "accepted")
            except EndpointError as error: print("Client", error)
```

```text
RequestOptions timeout accepted
Client timeout= must be a positive number of seconds, got Fraction(5, 2)
RequestOptions timeout accepted
Client timeout= must be a positive number of seconds, got Decimal('2.5')
RequestOptions deadline accepted
Client deadline= must be a positive number of seconds, got Fraction(5, 2)
RequestOptions deadline accepted
Client deadline= must be a positive number of seconds, got Decimal('2.5')
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

## Cause

`check_seconds` tests `isinstance(value, (int, float))`. Per-call options go through `read_seconds` (`endpoint/src/endpoint/messages/options.py:96`), which hunt 001 taught to convert anything with `__float__` or `__index__`. The client's check was not changed with it.

## Context

- **Known as U-71**, retested. numpy itself was not installed; a class with only `__index__`, as a numpy integer has, is refused by the client and accepted per call too.
- **Callers:** `BaseClient.__init__`, `endpoint/src/endpoint/clients/base.py:157-158`, for `timeout` and `deadline`, both client forms.
- **Same fault elsewhere:** `HTTPXTransport(timeout=Fraction(5, 2))` gives its value to HTTPX unread and fails too, on the first call; see Unproven.
- **Must keep working:** zero, negative, NaN and text stay refused (`endpoint/tests/test_settings.py:51-52`); `math.inf` stays accepted.
- **Useful:** the value must be converted, not only let through: a socket refuses a `Fraction`. messages.options-02 limits both values later, in `build_call`, and fits with this. messages.origins-01 also edits `clients/checks.py`, in `check_host`.

Legacy HUNT-002/clients.checks-01 · local/endpoint/hunts/002/findings.md:107 · local/endpoint/hunts/002/modules/clients.checks.md:6

`endpoint/src/endpoint/clients/checks.py:148-162`, `check_seconds`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-71 · remaining.md:183 · **U-71**, `clients.checks`: The client's time limits refuse `Fraction` and numpy integers, which per-call options accept. From messages.options-01. **Retested.**

## Fix

Use the same reader and return what it gives. Add `read_seconds` to `__all__` in `messages/options.py` and export it from `endpoint.messages`.

```python
# clients/checks.py
def check_seconds(name: str, value: Any) -> float | None:
    """Return a time limit as an `int` or `float`, or `None` for none."""
    if value is None:
        return None
    seconds = read_seconds(value)
    if not seconds > 0:
        raise ConfigurationError(
            f"{name}= must be a positive number of seconds, got {value!r}",
        )
    return seconds

# clients/base.py
timeout  = check_seconds("timeout", timeout)
deadline = check_seconds("deadline", deadline)
```

- **Tried:** yes; all four are then accepted. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean.
- **Behavior changes:** values refused today are accepted and converted.
- **Trade-offs:** none
- **Rejected:** refusing them per call too: hunt 001 chose to accept them there.

## Test

In `endpoint/tests/test_settings.py`: a client given `Fraction(5, 2)` as `timeout` and as `deadline` holds `2.5`, of type `float`, in `runtime.timeout` and `runtime.deadline`.

## Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. With the fix all eight are accepted.
- Applied before and after messages.options-02 with the same result.
- Low is right, and the fix is small: one shared reader in place of two rules.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. A client's timeout and deadline are read as a call's are. Integrated baseline at 23987ad0d6e5d9353b1373006a40513c0f72a40e: 3954 passed, 22 skipped on 3.12.10; 3975 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
