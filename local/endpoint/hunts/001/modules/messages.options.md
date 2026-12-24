# Module: messages.options

- Stage: verified
- File: endpoint/src/endpoint/messages/options.py

## messages.options-01: Per-call time limits are not checked

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/options.py:15-54`, `endpoint/src/endpoint/messages/options.py:41`, `endpoint/src/endpoint/messages/options.py:42`. `RequestOptions`, lines 15-54 (`timeout` line 41, `deadline` line 42)
- Files: `endpoint/src/endpoint/messages/options.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: Should `RequestOptions` refuse a bad time limit when it is built? Recommended: Yes.
- Note: none

### Problem

The client refuses a `timeout` or `deadline` that is zero, negative, NaN or not a number (`check_seconds`, from I-015). `RequestOptions` takes the same values unchecked. On a real socket `timeout=-1`, NaN and `"5"` escape as raw `ValueError` or `TypeError`, not as an Endpoint error. `deadline=nan` does the same, and `deadline="5"` raises a raw `TypeError` even on the mock. `MockTransport` accepts the bad timeouts, so an SDK's tests pass. It meets anyone who reads a timeout from config or computes it.

### Evidence

Script against a loopback server (`ThreadingHTTPServer`, `HOST` set to it), each call `api.request("GET", "/x", dict, options=RequestOptions(**kw))`:

      timeout=-1    -> ValueError Timeout value out of range
      timeout=0     -> TransportError ... [WinError 10035] A non-blocking socket operation could not be completed immediately
      timeout=nan   -> ValueError Invalid value NaN (not a number)
      timeout='5'   -> TypeError must be real number, not str
      deadline=nan  -> ValueError Invalid value NaN (not a number)

  On `MockTransport`: `timeout=-1|0|nan|"5"` all succeed; `deadline="5"` raises `TypeError unsupported operand type(s) for +: 'float' and 'str'`. The client's own `timeout=-1` raises `ConfigurationError` (`clients/base.py:144`).

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/options.py:14-54`:

```python

@dataclass(frozen=True, slots=True)
class RequestOptions:
    """Per-call settings an operation accepts by declaring a parameter.

    An operation opts in with ``options: RequestOptions | None = None``.
    The parameter is recognised by its annotation, whatever its name.

    Attributes
    ----------
    timeout : `float` | `None`
        Seconds for one attempt. Left out, the client's applies. `None`
        leaves it to the transport, and ``math.inf`` sets no limit.
    deadline : `float` | `None`
        Seconds for the whole call, retries and waits included. Left
        out, the client's applies. `None` sets no limit.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str | None]`
        Extra headers, winning over every declared one. `None` leaves out
        the declared one of that name.
    params : `Mapping[str, str | None]`
        Extra query parameters, winning over every declared one. `None`
        leaves out the declared one of that name.
    """

    timeout:         float | EllipsisType | None = ...
    deadline:        float | EllipsisType | None = ...
    idempotency_key: str | None                  = field(
        default = None,
        repr    = False,
    )
    headers:         Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
    params:          Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
```

### Context

- **Callers:** `RequestOptions` is used at `endpoint/src/endpoint/binding/resolve.py:186`, `endpoint/src/endpoint/clients/async_client.py:73`, `endpoint/src/endpoint/clients/async_client.py:86`, `endpoint/src/endpoint/clients/async_client.py:98`, `endpoint/src/endpoint/clients/base.py:294`, `endpoint/src/endpoint/clients/client.py:96`, `endpoint/src/endpoint/clients/client.py:109`, `endpoint/src/endpoint/clients/client.py:121` and 11 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_pages.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

The fix passes the suite (1610 passed with its tests), ruff and mypy.

**First proposal:**

Check at construction. `messages` may import `errors`.

```python
import math

from endpoint.errors import RequestValidationError
...
    def __post_init__(self) -> None:
        # A spent deadline is left to raise `DeadlineExceededError`.
        for name, value, floor in (
            ("timeout", self.timeout, 0),
            ("deadline", self.deadline, -math.inf),
        ):
            if value is ... or value is None:
                continue
            if not isinstance(value, (int, float)) or not value > floor:
                raise RequestValidationError(
                    f"{name}= must be a positive number of seconds, "
                    f"got {value!r}",
                )
```

  Add to the class docstring:

```
Raises
------
`RequestValidationError`
    If `timeout` is zero or negative, or either time limit is NaN or
    not a number.
```

  Tried in a copy: 1603 passed, 1 skipped on 3.14; 1601 passed, 3 skipped on 3.12; ruff and mypy clean; pyright clean on the module.

**Trade-offs and behavior changes:**

The error moves from the call to the `RequestOptions(...)` line. Old and new, compared on odd inputs:
  - `timeout=-1`, `0`, NaN, `"5"`: worked on `MockTransport` (failed on a real socket); now refused everywhere.
  - `timeout=Decimal/Fraction`: worked on `MockTransport`, raised `TypeError` on a socket; now refused.
  - `deadline=Fraction(5)`: worked (it is added to a float); now refused.
  - `deadline=-inf`: raised `DeadlineExceededError`; now `RequestValidationError`.
  - Number types that are not `int` or `float` subclasses (such as numpy integers) are refused, as the client already does.
  - `deadline=0` and `-1` still raise `DeadlineExceededError`, on purpose: a caller passing the time left of a budget gets the right error. The client refuses these, so the two rules differ here.
  - `timeout=True`, `math.inf`, `None`: unchanged.

  Cost: `RequestOptions()` 0.84 to 1.06 µs; with both limits 1.01 to 1.49 µs. A whole mock call measured 53.3 and 53.5 µs, so no visible change. No public signature changes.

### Test

Fails 6 cases today, passes with the fix.

```python
@pytest.mark.parametrize("settings", [
    {"timeout": -1}, {"timeout": 0}, {"timeout": math.nan},
    {"timeout": "5"}, {"deadline": math.nan}, {"deadline": "5"},
])
def test_a_time_limit_that_is_no_number_of_seconds_is_refused(settings):
    with pytest.raises(RequestValidationError, match="seconds"):
        RequestOptions(**settings)


def test_a_spent_deadline_and_no_limit_are_accepted():
    RequestOptions(deadline=0)
    RequestOptions(deadline=-1, timeout=math.inf)
    RequestOptions(deadline=None, timeout=None)
```

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- real on 3.14 and 3.12 over a loopback socket, but low: the bad value fails loudly on a real transport and no caller or example computes one Severity was medium when first reported.

## messages.options-02: `idempotency_key` docstring says `None` always generates a key

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/options.py:30-32`. `RequestOptions` docstring, lines 30-32
- Files: `endpoint/src/endpoint/messages/options.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says `None` "generates one where the client declares a header for it". It does not for `GET`, `HEAD`, `PUT`, `DELETE` and other idempotent methods. It also does not when a key is already among the headers. The docstring does not say either that a key is refused when the client declares no header.

### Evidence

Client with `IDEMPOTENCY_HEADER = "Idempotency-Key"`, `request(method, "/x", dict)`, printing the header sent:

      GET None
      PUT None
      DELETE None
      POST a6a732a3c5fe47c4ade07462f3d66ef7
      PATCH b9451aaae791487abad86981505aa05b

  `engine/requests.py:93-108`: the key comes from the headers first, is generated only if `method.upper() not in IDEMPOTENT_METHODS`, and a given key without a declared header raises `RequestValidationError`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/options.py:29-33`:

```python
        out, the client's applies. `None` sets no limit.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str | None]`
```

### Context

- **Callers:** `RequestOptions` is used at `endpoint/src/endpoint/binding/resolve.py:186`, `endpoint/src/endpoint/clients/async_client.py:73`, `endpoint/src/endpoint/clients/async_client.py:86`, `endpoint/src/endpoint/clients/async_client.py:98`, `endpoint/src/endpoint/clients/base.py:294`, `endpoint/src/endpoint/clients/client.py:96`, `endpoint/src/endpoint/clients/client.py:109`, `endpoint/src/endpoint/clients/client.py:121` and 11 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_pages.py`.

### Fix

```
idempotency_key : `str` | `None`
    The key that lets the API recognise a repeated mutation. A client
    that declares no header for it refuses one. `None` keeps a key
    already among the headers, else generates one for a method
    unsafe to repeat, where the client declares the header.
```
  Tried in a copy: 1603 passed, 1 skipped; ruff, mypy and `lint_docs.py` clean.

**Trade-offs and behavior changes:**

None. Docstring only; `tests/public_interface.txt` still matches (full suite run).

### Test

None needed for text. The behavior is as intended.

### Verified

confirmed -- header output rerun; matches `engine/requests.py`

## messages.options-03: Nothing checks that the key, headers and params stay out of `repr`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/options.py:45`, `endpoint/src/endpoint/messages/options.py:49`, `endpoint/src/endpoint/messages/options.py:53`. lines 45, 49, 53 (`repr = False`)
- Files: `endpoint/tests/test_settings.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

These three fields may hold a credential (an `Authorization` header, a query API key). Removing any one `repr = False` passes the whole suite, so a later edit could put secrets into logs and tracebacks unnoticed.

### Evidence

Mutations 4, 5 and 6 below: each gives 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 45 | key `repr` to `True` | `tests` | survived | messages.options-03 |
| 5 | 49 | headers `repr` to `True` | `tests` | survived | messages.options-03 |
| 6 | 53 | params `repr` to `True` | `tests` | survived | messages.options-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/options.py:44-54`:

```python
        default = None,
        repr    = False,
    )
    headers:         Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
    params:          Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

Add the test below, for example to `tests/test_settings.py`. No source change.

**Trade-offs and behavior changes:**

None. One test.

### Test

Passes on the current code and fails on each of the three mutants (run for each).

```python
def test_options_hide_what_may_be_a_credential():
    options = RequestOptions(
        idempotency_key = "k-secret",
        headers         = {"Authorization": "h-secret"},
        params          = {"key": "p-secret"},
    )
    assert "secret" not in repr(options)
```

### Verified

confirmed -- mutations 4, 5 and 6 rerun: each passes the full `tests` folder and fails with the test

## Considered

- `...` as "left out" and `None` as "off": needed to switch off a client default for one call (I-045). `idempotency_key` uses `None` because there is no client default to switch off.
- `frozen=True` with `dict` fields, so `hash(options)` raises `TypeError`: nothing hashes it. The dicts are not copied, but `build_call` copies what it uses into the `Request`, and later pages are built from that.
- `headers=None` or `params=None` raises a raw `AttributeError`: the annotation refuses it, so a type checker catches it.
- `params` do not replace a query written into the URL (`"/x?page=1"` with `params={"page": "2"}` sends both). A URL is sent as given; "declared" means the client's and the operation's parameters.
- The module holds only the data; merging lives in `engine/requests.py`. That fits `messages` and the layer test.
- `elsewhere.md` has no entry about this module.

Every mutation tried is in `../original/modules/messages.options.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `idempotency_key=""` is sent as an empty header, and `may_repeat` then treats a `POST` as safe to retry (`request.idempotency_key is not None`). An API that ignores an empty key would see the mutation twice. What would settle it: an API that is known to accept and ignore an empty key.
