# errors.rules
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## errors.rules-01: The status table is tested against itself
- Verdict:   confirmed -- all five mutants pass the full suite on 3.14, and the written-out table fails on each
- Final severity: low
- Where:     `STATUS_ERRORS`, line 32; `tests/test_core.py` line 276
- Type:      test
- Severity:  low
- Problem:   The test takes its cases from `STATUS_ERRORS`, so it expects whatever the table says. Five changes to the table pass the whole `tests` folder: removing 304, 400, 409 or 422, and mapping 409 to `BadRequestError`. Any of them would break a caller's `except ConflictError:` (or the other class) with no test failing.
- Evidence:  The test:
  ```python
  @pytest.mark.parametrize("status, expected", sorted(STATUS_ERRORS.items()))
  def test_each_mapped_status_resolves(status, expected):
      assert status_error(status) is expected
  ```
  Mutation rows 1, 2, 6, 7 and 9 below. Unmutated copy: `1603 passed, 1 skipped`. Each of those mutants also: exit code 0.
- Fix:       Write the table out in the test. Import the six classes `test_core.py` does not import yet, and drop the `STATUS_ERRORS` import.
  ```python
  @pytest.mark.parametrize("status, expected", [
      (304, NotModifiedError),
      (400, BadRequestError),
      (401, AuthenticationError),
      (403, ForbiddenError),
      (404, NotFoundError),
      (409, ConflictError),
      (422, UnprocessableEntityError),
      (429, RateLimitError),
  ])
  def test_each_mapped_status_resolves(status, expected):
      assert status_error(status) is expected
  ```
- Trade-off: The table is written twice. A new status must be added to both. No API change.
- Test:      This is the test. In a copy it passes (`1603 passed, 1 skipped`), and all five mutants then fail with `1 failed`.

## errors.rules-02: `status_error` has an `overrides` parameter that only tests use
- Verdict:   confirmed -- no caller outside the tests, checked in `src`, `tests`, `examples`, `docs` and the changelog. It does not conflict with components.base-01, which adds `check_errors` to the same module: both were applied together and pass
- Final severity: low
- Decision: `status_error` is in `endpoint.errors.__all__`. May its unused `overrides` parameter be removed?
- Where:     `status_error`, lines 91-111
- Type:      simplicity
- Severity:  low
- Problem:   The docstring says `overrides` holds the "per-operation or per-component mappings that win over the defaults". The engine never passes it. Real overrides are merged in `operations/base.py` (line 272) and read by `error_class` with `rules.get(status)`, which also handles function rules. A reader is led to a second override path that does not run.
- Evidence:  Every call to `status_error` in `src`, `tests` and `examples`:
  ```
  src/endpoint/errors/rules.py:87            chosen or status_error(status)
  tests/test_core.py:278, 282, 286           status_error(status)
  tests/test_core.py:291-293, 299            status_error(..., overrides)   <- the only users
  examples/minecraft/tests/test_minecraft.py:500   status_error(status)
  ```
  `status_error` is not exported from `endpoint`, is not in `docs/reference.md` and is not in `tests/public_interface.txt`. The parameter has been there since the first commit of the module; no later caller appeared.
- Fix:       Remove the parameter and its branch.
  ```python
  def status_error(status: int) -> type[HTTPStatusError]:
      """Return the exception class for one HTTP status code.

      An exact match in `STATUS_ERRORS` wins, then the class for the status
      family. Any unmapped 5xx is `InternalServerError`; anything else
      unmapped is `HTTPStatusError`.
      """
      default = STATUS_ERRORS.get(status)
      if default is not None:
          return default

      if 500 <= status < 600:
          return InternalServerError

      return HTTPStatusError
  ```
  In `tests/test_core.py`, delete `test_a_status_an_override_leaves_out_keeps_its_own_class` and `test_an_override_wins_over_the_default`.
- Trade-off: `status_error` is in `endpoint.errors.__all__`, so code that imports it from there and passes `overrides` would break. Nothing in the repository does. The package has one public root, `endpoint`, which does not export it.
- Test:      The remaining `status_error` tests. With fixes 01 and 02 in a copy: `tests` and `examples` give `2034 passed, 1 skipped` on 3.14 and `2032 passed, 3 skipped` on 3.12; ruff and mypy pass. Pyright was not run.

## Elsewhere
### errors.rules-E1: Error maps on a component or an operation are not checked
- Verdict:   revised -- reproduced on 3.12 and 3.14, but low: mypy refuses a text key, and no example has one. Covered in two parts
- Final severity: low
- Owner: components.base-01 (`ERRORS`) and operations.base-02 (`errors=`)
- Module:    components.base (and operations.base for `errors=`); the check is `check_errors` in clients.checks
- Severity:  medium
- Problem:   I-015 made `ERRORS = {"404": Missing}` on a client raise `ConfigurationError`. The same map on a `Namespace` or `Resource`, or in `errors=` of an operation, is accepted and never matches, so the SDK's own exception is silently not raised. A value that is not callable is also accepted there, and the first matching response raises a bare `TypeError`. `check_errors` is called only from `clients/base.py` line 141. This is an incomplete fix of I-015.
- Evidence:  Same output on Python 3.12 and 3.14:
  ```python
  from endpoint import Client, Namespace, namespace, operation, NotFoundError, HTTPStatusError
  from endpoint.testing import MockTransport, Route

  class Missing(NotFoundError): ...

  class Things(Namespace[dict]):
      ERRORS = {"404": Missing}
      @operation.get("/")
      def one(self) -> dict: ...
      @operation.get("/", errors={"404": Missing})
      def two(self) -> dict: ...

  class Api(Client):
      HOST = "https://api.test"
      @namespace("/things")
      def things(self) -> Things: ...

  t = MockTransport([Route.json("GET", "/things", {}, 404)])
  api = Api(transport=t)
  for name in ("one", "two"):
      try: getattr(api.things, name)()
      except HTTPStatusError as e: print(name, type(e).__name__, e)

  class Bad(Things):
      ERRORS = {404: "missing"}

  class Api2(Client):
      HOST = "https://api.test"
      @namespace("/things")
      def things(self) -> Bad: ...

  try: Api2(transport=t).things.one()
  except Exception as e: print(type(e).__name__, e)
  ```
  ```
  one NotFoundError GET https://api.test/things returned 404
  two NotFoundError GET https://api.test/things returned 404
  TypeError 'str' object is not callable
  ```

## Mutations
Each mutant ran the whole `tests` folder with `-x` on Python 3.14, on a copy of the snapshot. The unmutated copy passed first (`1603 passed, 1 skipped`).

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | remove `304: NotModifiedError` | `tests` | SURVIVED | errors.rules-01 |
| 2 | 34 | remove `400: BadRequestError` | `tests` | SURVIVED | errors.rules-01 |
| 3 | 35 | remove `401: AuthenticationError` | `tests` | caught |  |
| 4 | 36 | remove `403: ForbiddenError` | `tests` | caught |  |
| 5 | 37 | remove `404: NotFoundError` | `tests` | caught |  |
| 6 | 38 | remove `409: ConflictError` | `tests` | SURVIVED | errors.rules-01 |
| 7 | 39 | remove `422: UnprocessableEntityError` | `tests` | SURVIVED | errors.rules-01 |
| 8 | 40 | remove `429: RateLimitError` | `tests` | caught |  |
| 9 | 38 | `409: ConflictError` -> `409: BadRequestError` | `tests` | SURVIVED | errors.rules-01 |
| 10 | 71 | `response_error` does not pass `base` | `tests` | caught |  |
| 11 | 72 | message without the request | `tests` | caught |  |
| 12 | 72 | message without the status code | `tests` | caught |  |
| 13 | 73 | drop `response.is_success` from the condition | `tests` | caught |  |
| 14 | 73 | never add `expected` | `tests` | caught |  |
| 15 | 74 | `expected` text without the number | `tests` | caught |  |
| 16 | 75 | always raise plain `HTTPStatusError` | `tests` | caught |  |
| 17 | 85 | ignore `rules` | `tests` | caught |  |
| 18 | 86 | a function rule is never called | `tests` | caught |  |
| 19 | 86 | an exception class is called like a function | `tests` | caught |  |
| 20 | 87 | `None` falls back to `HTTPStatusError`, not the status default | `tests` | caught |  |
| 21 | 88 | never combine with `base` | `tests` | caught |  |
| 22 | 109 | `overrides` never read | `tests` | caught | goes away with errors.rules-02 |
| 23 | 110 | return the override even when it is `None` | `tests` | caught |  |
| 24 | 114 | never use `STATUS_ERRORS` | `tests` | caught |  |
| 25 | 117 | `500 < status` | `tests` | caught |  |
| 26 | 117 | `status < 599` | `tests` | caught |  |
| 27 | 117 | `status <= 600` | `tests` | SURVIVED | Does not matter: 600 is not an HTTP status, so no server should send it. |
| 28 | 117 | `400 <= status` | `tests` | caught |  |
| 29 | 118 | 5xx returns `HTTPStatusError` | `tests` | caught |  |

## Considered and kept
- A function rule that returns `None` skips the maps further out and uses the framework default. So a client's `{403: MyForbidden}` is not used when a component's function for 403 returns `None`. The docstring of `response_error`, `operations.md` and `guides/errors.md` all say `None` means the framework's own class.
- A function rule that raises is not caught, so its exception replaces the status error. `read_message` catches, but a rule does not. `tests/test_failures.py` (the "error rule" case) expects the caller's exception to come out, with the stream closed.
- The rule runs twice for a retried or finally rejected call (retry policy, then the exception). This is a recorded decision.
- `chosen or status_error(status)` tests truth, not `is None`. A class is always true unless its metaclass says otherwise.
- `response_error` writes `response.request` into the message, which is `None` for a hand-built `Response`. Both transports and the mock router set it, and the request's `str` hides credentials.
- `STATUS_ERRORS` is a plain mutable dict in capitals. Nothing in the package writes to it, and `ERRORS` is the documented way to change a mapping.
- `examples/stripe/errors.py` has its own `STATUS_ERRORS` with another meaning. It is private to that example.
- The module's place and imports are right: it needs only `status.py` at run time, as `errors/__init__.py` promises.

## Unproven
None.
