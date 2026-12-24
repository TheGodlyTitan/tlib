# auth.bearer
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## auth.bearer-01: Nothing tests a custom scheme
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it
- Final severity: low
- Where:     `BearerAuth.apply`, lines 36-38
- Type:      test
- Severity:  low
- Problem:   `scheme` is public and documented for APIs that use another word. Ignoring it would pass the suite.
- Evidence:  Mutation 3 below survives the full `tests` folder. No test or example passes `scheme=`.
- Fix:
  ```python
  def test_bearer_auth_sends_the_scheme_it_was_given():
      request = Request("GET", "https://x.test/")
      applied = BearerAuth("t", scheme="token").apply(request)
      assert applied.headers["Authorization"] == "token t"
  ```
  It passes on the module and fails under the mutation.
- Trade-off: None. A new test only.
- Test:      This is the test.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 31 | No empty-token check | related | caught | |
| 2 | 28 | Default scheme `Token` | related | caught | |
| 3 | 37 | `scheme` ignored | tests | survived | auth.bearer-01 |
| 4 | 36 | Token sent in the query, not the header | related | caught | |
| 5 | 16 | Not frozen | related | caught | |
| 6 | 16 | Not slotted | tests | survived | Only memory use; not behaviour |
| 7 | 41 | `repr` shows the token | related | caught | |
| 8 | 41 | `repr` omits the scheme | tests | survived | Wording only |

"Related" is test_core, test_client, test_security, test_renewal, test_reliability, test_execution and test_public_interface.

## Considered and kept
- A token that is not text is sent as its text form: see auth.basic-01.
- The missing `Raises` section: see auth.api_key-02.
- A token holding a newline is not checked here. It fails when sent, and the error does not show the value (authentication guide).

## Unproven
None.
