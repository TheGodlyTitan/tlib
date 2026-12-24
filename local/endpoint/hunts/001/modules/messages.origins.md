# Module: messages.origins

- Stage: verified
- File: endpoint/src/endpoint/messages/origins.py

## messages.origins-01: hide_credentials shows the password of some malformed URLs

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/origins.py:33`, `endpoint/src/endpoint/messages/origins.py:37-44`. `USER_INFORMATION` (line 33), `hide_credentials` (lines 37-44)
- Files: `endpoint/src/endpoint/messages/origins.py`, `endpoint/tests/test_messages.py`
- Depends: messages.origins-02
- Status: open
- Question: none
- Note: none

### Problem

The docstring says the text need not be a valid URL. But the pattern only finds a password before the first `/`, `?` or `#`, and only after exactly two slashes or none. A password with an unencoded `/`, `?` or `#`, or a scheme typed with one or three slashes, is shown in full or in part. `check_host` puts that text in its `ConfigurationError`. With `/`, the client accepts the host, and its `repr` shows the password.

### Evidence

Same output on Python 3.12 and 3.14.
```python
from endpoint import Client
from endpoint.messages import hide_credentials
for url in ["https://user:SEC/RET@api.test", "https://user:SEC#RET@api.test",
            "https://user:SEC?RET@api.test", "https:/user:SECRET@api.test",
            "https:///user:SECRET@api.test"]:
    print(repr(url), "->", repr(hide_credentials(url)))
    try:
        print("   accepted:", repr(Client(host=url)))
    except Exception as e:
        print("  ", type(e).__name__, e)
```
```
'https://user:SEC/RET@api.test' -> 'https://user:SEC/RET@api.test'
   accepted: <Client https://user:SEC/RET@api.test open>
'https://user:SEC#RET@api.test' -> 'https://user:SEC#RET@api.test'
   ConfigurationError host 'https://user:SEC#RET@api.test' has a query or a fragment; ...
'https://user:SEC?RET@api.test' -> 'https://user:SEC'
   ConfigurationError host 'https://user:SEC' has a query or a fragment; ...
'https:/user:SECRET@api.test' -> 'https:/user:SECRET@api.test'
   ConfigurationError host 'https:/user:SECRET@api.test' is not a URL such as https://api.example.com
'https:///user:SECRET@api.test' -> 'https:///user:SECRET@api.test'
   ConfigurationError host 'https:///user:SECRET@api.test' is not a URL such as https://api.example.com
```
The property test `test_a_password_is_never_shown` draws passwords from letters and `%.-:@` only, so it cannot find this.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/origins.py:32-45`:

```python

USER_INFORMATION = re.compile(r"^([^/?#]*//)?[^/?#]*@")
"""Matches a URL up to the end of its username and password."""


def hide_credentials(url: str) -> str:
    """Return `url` as it may be logged, without its query or password.

    A signed URL carries a credential in its query. The text need not be
    a valid URL, since the error reporting a bad one shows it too.
    """
    address = url.partition("?")[0]
    return USER_INFORMATION.sub(r"\1", address)

```

### Context

- **Callers:** `USER_INFORMATION` is not used elsewhere in the package by name; `hide_credentials` is used at `endpoint/src/endpoint/clients/base.py:306`, `endpoint/src/endpoint/clients/checks.py:35`. Found by searching for the name.
- **Related findings:** messages.addresses-03, messages.template-01, clients.checks-03, transports.httpx_messages-03.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.origins-01 before transports.httpx_messages-03. Use its corrected pattern: the first one prints a password that is hidden today.
- clients.checks-03 needs messages.origins-01 (phase 2), or its message prints a password.

**The verifier's correction. It wins over the first proposal below:**

The scheme group `[^/?#]*:/+` also swallows `user:pw@host:/`, so `user:SECRET@h:/x` and `u:SECRET@api.test:/v1` are printed in full (today: `h:/x`, `api.test:/v1`). A scheme holds no `@` or `:`; use `r"^([^/?#@:]*:/+|//)?"` as the first line of the pattern, the rest unchanged, and add `"user:SECRET@h.test:/x"` to the test. With that: all five URLs are hidden, 1609 passed, ruff and mypy clean, and no difference from today on 100,000 valid URLs. This function is the one owner for malformed URLs; messages.addresses-03, messages.template-01, clients.checks-03 (whose refusal of `SEC/RET` prints the host) and transports.httpx_messages-03 all print through it. The last also needs its own change, since HTTPX quotes the password itself.

**First proposal:**

Allow any number of slashes. Where the text after `user:` is not a port, hide up to the next `@`. Remove the user information before cutting the query.
```python
USER_INFORMATION = re.compile(
    r"^([^/?#]*:/+|//)?"
    r"(?:[^/?#@\[]*:(?!\d*(?:[/?#]|$))[^@]*@)?"
    r"(?:[^/?#]*@)?",
)
```
```python
# in hide_credentials
return USER_INFORMATION.sub(r"\1", url).partition("?")[0]
```
Tested alone on a copy: all five URLs above are hidden. The full `tests` folder passes on 3.12 and 3.14, and ruff and mypy pass.

**Trade-offs and behavior changes:**

No public signature changes. A fuzz of 200,000 URLs with digit-only ports and encoded user information gave no difference from the old output. Differences on invalid text: a non-numeric port followed by a path with `@` now loses that part (`https://h.test:{port}/@me` -> `https://me`; same for the relative text `a:b/@me` -> `me`). Still shown: a password that starts with digits, or nothing, and then `/`, `?` or `#` (`user:12/34@`), because it reads as a port. Time per call: 1.19 -> 1.32 us for a plain URL.

### Test

A parametrized test that `"SEC" not in hide_credentials(url)` for the five URLs above.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- the leak is real, but the proposed pattern newly shows a password it hides today

## messages.origins-02: No test fails if same_origin ignores the scheme

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/origins.py:53`. `same_origin`, line 53
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Every test that changes the scheme also changes the default port, so the port alone tells the two apart. If the scheme comparison were lost, a redirect from `https://host` to `http://host:443` would keep the credentials and send them in clear text. The code is correct today.

### Evidence

Mutation 14: `origin_of(first)[1:] == origin_of(second)[1:]` passes the full `tests` folder (1603 passed, 1 skipped).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 14 | 53 | `same_origin` ignores the scheme | tests | survived | messages.origins-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/origins.py:52-54`:

```python
    """
    return origin_of(first) == origin_of(second)

```

### Context

- **Callers:** `same_origin` is used at `endpoint/src/endpoint/engine/hops.py:129`, `endpoint/src/endpoint/engine/runtime.py:170`, `endpoint/src/endpoint/operations/pages.py:69`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_messages.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Low because the code is correct today. It guards whether credentials leave over plain HTTP, so it is worth adding.

**First proposal:**

Add one case to `test_any_other_scheme_host_or_port_is_another_origin` in `tests/test_messages.py`:
```python
"http://a.test:443",
```
Checked: it passes on the unchanged module and fails on the mutant.

**Trade-offs and behavior changes:**

None. Test only; `tests/test_messages.py` passes with it (39 passed).

### Test

The added case.

### Verified

confirmed -- mutation 14 rerun: passes the full `tests` folder and fails with the added case

## Considered

- `same_origin` disagreeing with `httpx2`: not found. 600,000 random URLs (about 28,000 distinct origins) gave no pair judged equal here that `httpx2` reads as different scheme, host or port, on 3.12 and 3.14. This includes the Kelvin sign, which both read as `k`.
- Hosts are compared as written: a punycode and a Unicode spelling, or a trailing dot, count as different origins. This errs on the safe side, because credentials are dropped.
- A port that is not a number gives `None`, and so does a missing port on a scheme other than http and https. So `ftp://a.test` equals `ftp://a.test:port`, though the docstring says `None` matches only another bad port. Only http and https URLs are sent, so no caller meets it.
- `CREDENTIAL_HEADERS` has four names, so a hand-set header with another name crosses origins. `docs/guides/authentication.md` says so, and `Auth.apply` is not run off the origin.
- `hide_credentials` keeps the fragment. Its contract names the query and the password only, and a signed URL carries its secret in the query.
- `__all__` lists `DEFAULT_PORTS` and `USER_INFORMATION`, which only this module uses. The package `__init__` does not re-export them, so it costs nothing.
- `same_origin` parses the base URL again on each call. `urlsplit` caches, and the path is not hot enough to matter.

Every mutation tried is in `../original/modules/messages.origins.md`.

## Minor

- none

## Unproven

- none
