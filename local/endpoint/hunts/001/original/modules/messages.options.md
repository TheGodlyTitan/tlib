# messages.options
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## messages.options-01: Per-call time limits are not checked
- Verdict:   revised -- real on 3.14 and 3.12 over a loopback socket, but low: the bad value fails loudly on a real transport and no caller or example computes one
- Final severity: low
- Correction: The fix passes the suite (1610 passed with its tests), ruff and mypy.
- Decision: Should `RequestOptions` refuse a bad time limit when built (`RequestValidationError`, with `deadline` <= 0 still allowed), although the client refuses `deadline=0` with `ConfigurationError`?
- Where:     `RequestOptions`, lines 15-54 (`timeout` line 41, `deadline` line 42)
- Type:      bug
- Severity:  medium
- Problem:   The client refuses a `timeout` or `deadline` that is zero, negative, NaN or not a number (`check_seconds`, from I-015). `RequestOptions` takes the same values unchecked. On a real socket `timeout=-1`, NaN and `"5"` escape as raw `ValueError` or `TypeError`, not as an Endpoint error. `deadline=nan` does the same, and `deadline="5"` raises a raw `TypeError` even on the mock. `MockTransport` accepts the bad timeouts, so an SDK's tests pass. It meets anyone who reads a timeout from config or computes it.
- Evidence:  Script against a loopback server (`ThreadingHTTPServer`, `HOST` set to it), each call `api.request("GET", "/x", dict, options=RequestOptions(**kw))`:

        timeout=-1    -> ValueError Timeout value out of range
        timeout=0     -> TransportError ... [WinError 10035] A non-blocking socket operation could not be completed immediately
        timeout=nan   -> ValueError Invalid value NaN (not a number)
        timeout='5'   -> TypeError must be real number, not str
        deadline=nan  -> ValueError Invalid value NaN (not a number)

    On `MockTransport`: `timeout=-1|0|nan|"5"` all succeed; `deadline="5"` raises `TypeError unsupported operand type(s) for +: 'float' and 'str'`. The client's own `timeout=-1` raises `ConfigurationError` (`clients/base.py:144`).
- Fix:       Check at construction. `messages` may import `errors`.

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
- Trade-off: The error moves from the call to the `RequestOptions(...)` line. Old and new, compared on odd inputs:
    - `timeout=-1`, `0`, NaN, `"5"`: worked on `MockTransport` (failed on a real socket); now refused everywhere.
    - `timeout=Decimal/Fraction`: worked on `MockTransport`, raised `TypeError` on a socket; now refused.
    - `deadline=Fraction(5)`: worked (it is added to a float); now refused.
    - `deadline=-inf`: raised `DeadlineExceededError`; now `RequestValidationError`.
    - Number types that are not `int` or `float` subclasses (such as numpy integers) are refused, as the client already does.
    - `deadline=0` and `-1` still raise `DeadlineExceededError`, on purpose: a caller passing the time left of a budget gets the right error. The client refuses these, so the two rules differ here.
    - `timeout=True`, `math.inf`, `None`: unchanged.

    Cost: `RequestOptions()` 0.84 to 1.06 µs; with both limits 1.01 to 1.49 µs. A whole mock call measured 53.3 and 53.5 µs, so no visible change. No public signature changes.
- Test:      Fails 6 cases today, passes with the fix.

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

## messages.options-02: `idempotency_key` docstring says `None` always generates a key
- Verdict:   confirmed -- header output rerun; matches `engine/requests.py`
- Final severity: low
- Where:     `RequestOptions` docstring, lines 30-32
- Type:      contract
- Severity:  low
- Problem:   The docstring says `None` "generates one where the client declares a header for it". It does not for `GET`, `HEAD`, `PUT`, `DELETE` and other idempotent methods. It also does not when a key is already among the headers. The docstring does not say either that a key is refused when the client declares no header.
- Evidence:  Client with `IDEMPOTENCY_HEADER = "Idempotency-Key"`, `request(method, "/x", dict)`, printing the header sent:

        GET None
        PUT None
        DELETE None
        POST a6a732a3c5fe47c4ade07462f3d66ef7
        PATCH b9451aaae791487abad86981505aa05b

    `engine/requests.py:93-108`: the key comes from the headers first, is generated only if `method.upper() not in IDEMPOTENT_METHODS`, and a given key without a declared header raises `RequestValidationError`.
- Fix:
    ```
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. A client
        that declares no header for it refuses one. `None` keeps a key
        already among the headers, else generates one for a method
        unsafe to repeat, where the client declares the header.
    ```
    Tried in a copy: 1603 passed, 1 skipped; ruff, mypy and `lint_docs.py` clean.
- Trade-off: None. Docstring only; `tests/public_interface.txt` still matches (full suite run).
- Test:      None needed for text. The behavior is as intended.

## messages.options-03: Nothing checks that the key, headers and params stay out of `repr`
- Verdict:   confirmed -- mutations 4, 5 and 6 rerun: each passes the full `tests` folder and fails with the test
- Final severity: low
- Where:     lines 45, 49, 53 (`repr = False`)
- Type:      test
- Severity:  low
- Problem:   These three fields may hold a credential (an `Authorization` header, a query API key). Removing any one `repr = False` passes the whole suite, so a later edit could put secrets into logs and tracebacks unnoticed.
- Evidence:  Mutations 4, 5 and 6 below: each gives 1603 passed, 1 skipped.
- Fix:       Add the test below, for example to `tests/test_settings.py`. No source change.
- Trade-off: None. One test.
- Test:      Passes on the current code and fails on each of the three mutants (run for each).

    ```python
    def test_options_hide_what_may_be_a_credential():
        options = RequestOptions(
            idempotency_key = "k-secret",
            headers         = {"Authorization": "h-secret"},
            params          = {"key": "p-secret"},
        )
        assert "secret" not in repr(options)
    ```

## Elsewhere
### messages.options-E1: `options.params` values reach the URL as their Python `repr`
- Verdict:   confirmed -- covered by engine.requests-01
- Owner: engine.requests-01
- Module:    engine.requests
- Severity:  medium
- Problem:   `build_call` (lines 112-118) puts `options.params` values straight into `Request.params`, without `encode_query` and without a type check. A list, a `bool` or any object is sent as its `repr`. Headers of the same declared type are refused when not text, and `request(params=...)` goes through `encode_query`. This looks like an incomplete fix of I-005. A caller whose values come from untyped data (`Any`) gets wrong requests with no error.
- Evidence:  Loopback server, `request("GET", "/x", dict, options=RequestOptions(params=...))`, path received:

        {"id": [1, 2]}   -> /x?id=%5B1%2C%202%5D
        {"f": True}      -> /x?f=True
        {"f": object()}  -> /x?f=%3Cobject%20object%20at%200x0000017DDCCB1850%3E
        {"f": b"x"}      -> /x?f=x
        headers={"X": 2} -> RequestValidationError header 'X' must be text, got int

    A likely fix (not tried) is to pass each value through `encode_query`, as `direct_call` does.

### messages.options-E2: A walk that follows a link drops `options.params`, while the guide says it keeps them
- Verdict:   confirmed -- covered by operations.pages-01
- Final severity: low
- Owner: operations.pages-01
- Module:    operations.pages
- Severity:  low
- Problem:   `next_call` sets `params=()` for a link, so `RequestOptions(params=...)` applies to the first page only. `docs/guides/pagination.md` ("What every page shares") says later pages keep the call's `RequestOptions`. Dropping them looks intended, because a link is sent as given, and the `next_call` docstring does not list params as kept. So the guide is what is wrong.
- Evidence:  A listing with `next_page=lambda page, sent: page.next`, first page `next` = `https://api.test/things?cursor=2`, walked with `options=RequestOptions(params={"lang": "en"})`:

        https://api.test/things           (('lang', 'en'),)
        https://api.test/things?cursor=2  (('cursor', '2'),)

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | unmutated copy | `tests` | 1603 passed, 1 skipped | baseline |
| 1 | 41 | `timeout` default `...` to `None` | `tests` | caught (7 failed) | - |
| 2 | 42 | `deadline` default `...` to `None` | `tests` | caught (23 failed) | - |
| 3 | 44 | `idempotency_key` default `None` to `'x'` | `tests -x` | caught | - (without `-x` the run hung and was stopped) |
| 4 | 45 | key `repr` to `True` | `tests` | survived | messages.options-03 |
| 5 | 49 | headers `repr` to `True` | `tests` | survived | messages.options-03 |
| 6 | 53 | params `repr` to `True` | `tests` | survived | messages.options-03 |
| 7 | 15 | `frozen=False` | `tests` | survived | Does not matter: no code assigns to the options or hashes them |
| 8 | 15 | `slots=False` | `tests` | survived | Does not matter: memory and typo protection only |
| 9 | 48 | `headers` default `{}` to `{'X': '1'}` | `tests -x` | caught | - |
| 10 | 52 | `params` default `{}` to `{'x': '1'}` | `tests -x` | caught | - |

## Considered and kept
- `...` as "left out" and `None` as "off": needed to switch off a client default for one call (I-045). `idempotency_key` uses `None` because there is no client default to switch off.
- `frozen=True` with `dict` fields, so `hash(options)` raises `TypeError`: nothing hashes it. The dicts are not copied, but `build_call` copies what it uses into the `Request`, and later pages are built from that.
- `headers=None` or `params=None` raises a raw `AttributeError`: the annotation refuses it, so a type checker catches it.
- `params` do not replace a query written into the URL (`"/x?page=1"` with `params={"page": "2"}` sends both). A URL is sent as given; "declared" means the client's and the operation's parameters.
- The module holds only the data; merging lives in `engine/requests.py`. That fits `messages` and the layer test.
- `elsewhere.md` has no entry about this module.

## Unproven
- `idempotency_key=""` is sent as an empty header, and `may_repeat` then treats a `POST` as safe to retry (`request.idempotency_key is not None`). An API that ignores an empty key would see the mutation twice. What would settle it: an API that is known to accept and ignore an empty key.
