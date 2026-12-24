# Module: auth.basic

- Stage: verified
- File: endpoint/src/endpoint/auth/basic.py

## auth.basic-01: A credential that is not text is sent as something else

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/auth/basic.py:31-36`, `endpoint/src/endpoint/auth/bearer.py:30-32`, `endpoint/src/endpoint/auth/api_key.py:33-40`. `BasicAuth.__post_init__`, lines 31-36; also `BearerAuth.__post_init__` (bearer.py 30-32) and `ApiKeyAuth.__post_init__` (api_key.py 33-40)
- Files: `endpoint/src/endpoint/auth/basic.py`, `endpoint/src/endpoint/auth/bearer.py`, `endpoint/src/endpoint/auth/api_key.py`, `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The three classes format whatever they get. An unset environment variable is sent as the password `None`. A pydantic `SecretStr` is sent as `**********`. The caller sees only a 401. A type checker catches both, so this hits untyped code.

### Evidence

Each object was given to a client with a `MockTransport`, and the header or query it sent was printed.
```
BasicAuth("me", os.environ.get("NOPE"))   Basic bWU6Tm9uZQ==          (me:None)
BasicAuth(None, "p")                      TypeError: argument of type 'NoneType' is not a container or iterable
BasicAuth("me", SecretStr("real"))        Basic bWU6KioqKioqKioqKg==  (me:**********)
BearerAuth(SecretStr("real"))             Bearer **********
BearerAuth(b"real")                       Bearer b'real'
ApiKeyAuth(SecretStr("real"), "key", "query")   params hold the SecretStr, which urlencode writes as **********
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/basic.py:30-37`:

```python

    def __post_init__(self) -> None:
        if ":" in self.username:
            raise ConfigurationError(
                "BasicAuth was given a username containing a colon, which "
                "basic authentication cannot carry",
            )

```

`endpoint/src/endpoint/auth/bearer.py:29-33`:

```python

    def __post_init__(self) -> None:
        if not self.token:
            raise ConfigurationError("BearerAuth was given an empty token")

```

`endpoint/src/endpoint/auth/api_key.py:32-41`:

```python

    def __post_init__(self) -> None:
        if not self.key:
            raise ConfigurationError("ApiKeyAuth was given an empty key")
        if self.location not in ("header", "query"):
            raise ConfigurationError(
                f"ApiKeyAuth location must be 'header' or 'query', got "
                f"{self.location!r}",
            )

```

### Context

- **Callers:** `BasicAuth` is not used elsewhere in the package by name; `BearerAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** auth.api_key-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_security.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_transports.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- auth.basic-01 and auth.api_key-02 edit the same `Raises` sections.

**The verifier's correction. It wins over the first proposal below:**

`ApiKeyAuth(SecretStr("real"))` in a header is already refused at the first call (`RequestValidationError: header 'X-Api-Key' must be text`). The fix stands for all three classes. It adds "or not text" to the `Raises` sections that auth.api_key-02 adds, so make the two together.

**First proposal:**

Refuse anything but `str` when built.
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

**Trade-offs and behavior changes:**

These work today and would raise: a lazy secret object whose `__str__` gives the real value, `ApiKeyAuth(12345, "key", "query")`, and `BasicAuth("u", 123)`. `str` subclasses and empty passwords still work. The message names the type, never the value.

### Test

Each class raises `ConfigurationError` for `None` or `SecretStr`.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

### Verified

revised -- the wrong credentials are sent as shown, but `ApiKeyAuth` formats a wrong value only in the query

## auth.basic-02: `repr` shows an API key that is used as the username

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/auth/basic.py:44-45`. `BasicAuth.__repr__`, lines 44-45
- Files: `endpoint/src/endpoint/auth/basic.py`, `endpoint/docs/guides/authentication.md`, `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Many APIs take the key as the username, with an empty or dummy password. `repr` prints the username, so a log or traceback that shows the object shows the key. The authentication guide says "auth objects mask their secrets".

### Evidence

`repr(BasicAuth("sk_live_SECRET", ""))` gives `BasicAuth(username='sk_live_SECRET', password='***')`. Stripe takes the secret key as the Basic username: https://docs.stripe.com/api/authentication. `tests/test_security.py` already builds `BasicAuth("key", "")`, but checks only that a secret password is hidden.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 10 | 45 | `repr` hides the username | tests | survived | This is the auth.basic-02 fix |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/basic.py:43-45`:

```python

    def __repr__(self) -> str:
        return f"BasicAuth(username={self.username!r}, password='***')"
```

### Context

- **Callers:** `BasicAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_security.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_transports.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

None to the code. Medium because the API is named and `docs/guides/authentication.md` promises that auth objects mask their secrets. The class cannot tell a key from a user name, so hiding both is the smallest safe change. No test or example reads the user name from the `repr`.

**First proposal:**

```python
def __repr__(self) -> str:
    return "BasicAuth(username='***', password='***')"
```
Tested alone: `tests` and `examples` pass on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

An ordinary username no longer shows in logs, which can make a wrong account harder to spot. Masking only when the password is empty would miss APIs that use a dummy password. No signature changes.

### Test

`"SECRET" not in repr(BasicAuth("SECRET", ""))`.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

### Verified

confirmed -- `repr` prints the key; Stripe's documentation says "Provide your API key as the basic auth username value"

## auth.basic-03: Nothing tests a colon in the password or a non-ASCII one

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/auth/basic.py:32`, `endpoint/src/endpoint/auth/basic.py:40-41`. `BasicAuth`, lines 32 and 40-41
- Files: `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Refusing colons in the password, or changing the text or base64 encoding, would pass the suite. Only `user`/`pass` is ever encoded.

### Evidence

Mutations 2, 3 and 4 below survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 32 | Colon check also covers the password | tests | survived | auth.basic-03 |
| 3 | 40 | Latin-1 instead of UTF-8 | tests | survived | auth.basic-03 |
| 4 | 41 | URL-safe base64 | tests | survived | auth.basic-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/auth/basic.py:31-33`:

```python
    def __post_init__(self) -> None:
        if ":" in self.username:
            raise ConfigurationError(
```

`endpoint/src/endpoint/auth/basic.py:39-42`:

```python
        """Return `request` with its basic authorization header set."""
        pair    = f"{self.username}:{self.password}".encode()
        encoded = b64encode(pair).decode("ascii")
        return request.with_headers({"Authorization": f"Basic {encoded}"})
```

### Context

- **Callers:** `BasicAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_security.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_transports.py`.

### Fix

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

**Trade-offs and behavior changes:**

None. A new test only.

### Test

This is the test.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

### Verified

confirmed -- mutations 2 to 4 rerun: each passes the full `tests` folder and fails the proposed test

## Considered

- UTF-8 without a `charset` parameter. RFC 7617 leaves the default open, and UTF-8 is the common choice.
- Control characters are not refused. They are base64 encoded, so they cannot break the header.
- An empty username or password is allowed, since APIs that take a key use one.

Every mutation tried is in `../original/modules/auth.basic.md`.

## Minor

- none

## Unproven

- none
