# auth.basic
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## auth.basic-01: A credential that is not text is sent as something else
- Verdict:   revised -- the wrong credentials are sent as shown, but `ApiKeyAuth` formats a wrong value only in the query
- Final severity: low
- Correction: `ApiKeyAuth(SecretStr("real"))` in a header is already refused at the first call (`RequestValidationError: header 'X-Api-Key' must be text`). The fix stands for all three classes. It adds "or not text" to the `Raises` sections that auth.api_key-02 adds, so make the two together.
- Where:     `BasicAuth.__post_init__`, lines 31-36; also `BearerAuth.__post_init__` (bearer.py 30-32) and `ApiKeyAuth.__post_init__` (api_key.py 33-40)
- Type:      bug
- Severity:  low
- Problem:   The three classes format whatever they get. An unset environment variable is sent as the password `None`. A pydantic `SecretStr` is sent as `**********`. The caller sees only a 401. A type checker catches both, so this hits untyped code.
- Evidence:  Each object was given to a client with a `MockTransport`, and the header or query it sent was printed.
  ```
  BasicAuth("me", os.environ.get("NOPE"))   Basic bWU6Tm9uZQ==          (me:None)
  BasicAuth(None, "p")                      TypeError: argument of type 'NoneType' is not a container or iterable
  BasicAuth("me", SecretStr("real"))        Basic bWU6KioqKioqKioqKg==  (me:**********)
  BearerAuth(SecretStr("real"))             Bearer **********
  BearerAuth(b"real")                       Bearer b'real'
  ApiKeyAuth(SecretStr("real"), "key", "query")   params hold the SecretStr, which urlencode writes as **********
  ```
- Fix:       Refuse anything but `str` when built.
  ```python
  # basic.py, before the colon check
  for value in (self.username, self.password):
      if not isinstance(value, str):
          raise ConfigurationError(
              f"BasicAuth needs its username and password as str, got "
              f"{type(value).__name__}",
          )
  # bearer.py, after the empty check (api_key.py is the same with `key`)
  if not isinstance(self.token, str):
      raise ConfigurationError(
          f"BearerAuth needs its token as str, got "
          f"{type(self.token).__name__}",
      )
  ```
  Add "or is not text" to each `Raises` section (see auth.api_key-02). Code tested alone: `tests` and `examples` pass on 3.12 and 3.14, ruff and mypy are clean.
- Trade-off: These work today and would raise: a lazy secret object whose `__str__` gives the real value, `ApiKeyAuth(12345, "key", "query")`, and `BasicAuth("u", 123)`. `str` subclasses and empty passwords still work. The message names the type, never the value.
- Test:      Each class raises `ConfigurationError` for `None` or `SecretStr`.

## auth.basic-02: `repr` shows an API key that is used as the username
- Verdict:   confirmed -- `repr` prints the key; Stripe's documentation says "Provide your API key as the basic auth username value"
- Final severity: medium
- Correction: None to the code. Medium because the API is named and `docs/guides/authentication.md` promises that auth objects mask their secrets. The class cannot tell a key from a user name, so hiding both is the smallest safe change. No test or example reads the user name from the `repr`.
- Where:     `BasicAuth.__repr__`, lines 44-45
- Type:      bug
- Severity:  medium
- Problem:   Many APIs take the key as the username, with an empty or dummy password. `repr` prints the username, so a log or traceback that shows the object shows the key. The authentication guide says "auth objects mask their secrets".
- Evidence:  `repr(BasicAuth("sk_live_SECRET", ""))` gives `BasicAuth(username='sk_live_SECRET', password='***')`. Stripe takes the secret key as the Basic username: https://docs.stripe.com/api/authentication. `tests/test_security.py` already builds `BasicAuth("key", "")`, but checks only that a secret password is hidden.
- Fix:
  ```python
  def __repr__(self) -> str:
      return "BasicAuth(username='***', password='***')"
  ```
  Tested alone: `tests` and `examples` pass on 3.12 and 3.14, ruff and mypy are clean.
- Trade-off: An ordinary username no longer shows in logs, which can make a wrong account harder to spot. Masking only when the password is empty would miss APIs that use a dummy password. No signature changes.
- Test:      `"SECRET" not in repr(BasicAuth("SECRET", ""))`.

## auth.basic-03: Nothing tests a colon in the password or a non-ASCII one
- Verdict:   confirmed -- mutations 2 to 4 rerun: each passes the full `tests` folder and fails the proposed test
- Final severity: low
- Where:     `BasicAuth`, lines 32 and 40-41
- Type:      test
- Severity:  low
- Problem:   Refusing colons in the password, or changing the text or base64 encoding, would pass the suite. Only `user`/`pass` is ever encoded.
- Evidence:  Mutations 2, 3 and 4 below survive the full `tests` folder.
- Fix:
  ```python
  @pytest.mark.parametrize("password, header", [
      ("a:b", "Basic dTphOmI="),
      ("é>?",  "Basic dTrDqT4/"),
  ])
  def test_basic_auth_sends_any_password_as_utf8(password, header):
      request = Request("GET", "https://x.test/")
      applied = BasicAuth("u", password).apply(request)
      assert applied.headers["Authorization"] == header
  ```
  It passes on the module and fails under each of the three mutations.
- Trade-off: None. A new test only.
- Test:      This is the test.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 32 | No colon check | related | caught | |
| 2 | 32 | Colon check also covers the password | tests | survived | auth.basic-03 |
| 3 | 40 | Latin-1 instead of UTF-8 | tests | survived | auth.basic-03 |
| 4 | 41 | URL-safe base64 | tests | survived | auth.basic-03 |
| 5 | 40 | Username and password swapped | related | caught | |
| 6 | 42 | Scheme word in lower case | related | caught | |
| 7 | 17 | Not frozen | related | caught | |
| 8 | 17 | Not slotted | tests | survived | Only memory use; not behaviour |
| 9 | 45 | `repr` shows the password | related | caught | |
| 10 | 45 | `repr` hides the username | tests | survived | This is the auth.basic-02 fix |

"Related" is test_core, test_client, test_security, test_renewal, test_reliability, test_execution and test_public_interface.

## Considered and kept
- UTF-8 without a `charset` parameter. RFC 7617 leaves the default open, and UTF-8 is the common choice.
- Control characters are not refused. They are base64 encoded, so they cannot break the header.
- An empty username or password is allowed, since APIs that take a key use one.

## Unproven
None.
