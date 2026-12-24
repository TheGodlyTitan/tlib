# auth.none
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 1 rejected

## auth.none-01: The docstring offers `NoAuth` for operations, where it sends the credential
- Verdict:   confirmed -- `auth=NoAuth()` and `AUTH = NoAuth()` both send `Authorization: Bearer SECRET`; the docstring invites it
- Final severity: low
- Where:     `NoAuth` docstring, line 16
- Type:      contract
- Severity:  low
- Problem:   It says "for an operation or client". An operation's `auth=` and a component's `AUTH` take a `bool`. A `NoAuth()` there is truthy, so the client's credential is sent. A type checker rejects it, and no example does it.
- Evidence:
  ```python
  class Status(Namespace[dict]):
      @operation.get("/x", auth=NoAuth())
      def health(self) -> dict: ...

  class Open(Namespace[dict]):
      AUTH = NoAuth()
      @operation.get("/x")
      def health(self) -> dict: ...
  ```
  Each mounted on a client with `auth=BearerAuth("SECRET")` sends `Authorization: Bearer SECRET`.
- Fix:
  ```python
  """Applies nothing, for a client that needs no credential.

  Notes
  -----
  An operation or a component takes no auth object. Turn credentials off
  there with ``auth=False`` or ``AUTH = False``.
  """
  ```
  Tested alone: `tests`, ruff and mypy pass.
- Trade-off: None. Docstring only; checked with the suite.
- Test:      auth.none-E1 would make the wrong use fail loudly.

## Elsewhere
### auth.none-E1: A non-bool `auth=` or `AUTH` is accepted and counts as true
- Verdict:   rejected -- the behavior is real, but both names are typed `bool | None` and `mypy --strict` refuses `NoAuth()` in both places (run). The credential goes only to the client's own origin. auth.none-01 removes the one text that invited it, so the rejections in operations.base and components.base are right
- Module:    operations.base and components.base (`sends_auth`)
- Severity:  low
- Problem:   An auth object given where a `bool` belongs is silently read as "sign the request". The author may have meant other credentials, or none.
- Evidence:  The script in auth.none-01. A check that refuses anything but `bool` or `None` when the class is defined would catch it; not tested.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 20 | `apply` adds a header | related | caught | |
| 2 | 20 | `apply` returns `None` | related | caught | |
| 3 | 14 | Not frozen | tests | survived | The class has no fields to change |

"Related" is test_core, test_client, test_security, test_renewal, test_reliability, test_execution and test_public_interface.

## Considered and kept
- `NoAuth()` does the same as `auth=None` on a client. It is public and listed in the reference, so removing it would break callers for little gain.

## Unproven
None.
