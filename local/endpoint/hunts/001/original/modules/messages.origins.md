# messages.origins
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

## messages.origins-01: hide_credentials shows the password of some malformed URLs
- Verdict:   revised -- the leak is real, but the proposed pattern newly shows a password it hides today
- Final severity: low
- Correction: The scheme group `[^/?#]*:/+` also swallows `user:pw@host:/`, so `user:SECRET@h:/x` and `u:SECRET@api.test:/v1` are printed in full (today: `h:/x`, `api.test:/v1`). A scheme holds no `@` or `:`; use `r"^([^/?#@:]*:/+|//)?"` as the first line of the pattern, the rest unchanged, and add `"user:SECRET@h.test:/x"` to the test. With that: all five URLs are hidden, 1609 passed, ruff and mypy clean, and no difference from today on 100,000 valid URLs. This function is the one owner for malformed URLs; messages.addresses-03, messages.template-01, clients.checks-03 (whose refusal of `SEC/RET` prints the host) and transports.httpx_messages-03 all print through it. The last also needs its own change, since HTTPX quotes the password itself.
- Where:     `USER_INFORMATION` (line 33), `hide_credentials` (lines 37-44)
- Type:      bug
- Severity:  low
- Problem:   The docstring says the text need not be a valid URL. But the pattern only finds a password before the first `/`, `?` or `#`, and only after exactly two slashes or none. A password with an unencoded `/`, `?` or `#`, or a scheme typed with one or three slashes, is shown in full or in part. `check_host` puts that text in its `ConfigurationError`. With `/`, the client accepts the host, and its `repr` shows the password.
- Evidence:  Same output on Python 3.12 and 3.14.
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
- Fix:       Allow any number of slashes. Where the text after `user:` is not a port, hide up to the next `@`. Remove the user information before cutting the query.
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
- Trade-off: No public signature changes. A fuzz of 200,000 URLs with digit-only ports and encoded user information gave no difference from the old output. Differences on invalid text: a non-numeric port followed by a path with `@` now loses that part (`https://h.test:{port}/@me` -> `https://me`; same for the relative text `a:b/@me` -> `me`). Still shown: a password that starts with digits, or nothing, and then `/`, `?` or `#` (`user:12/34@`), because it reads as a port. Time per call: 1.19 -> 1.32 us for a plain URL.
- Test:      A parametrized test that `"SEC" not in hide_credentials(url)` for the five URLs above.

## messages.origins-02: No test fails if same_origin ignores the scheme
- Verdict:   confirmed -- mutation 14 rerun: passes the full `tests` folder and fails with the added case
- Final severity: low
- Correction: Low because the code is correct today. It guards whether credentials leave over plain HTTP, so it is worth adding.
- Where:     `same_origin`, line 53
- Type:      test
- Severity:  low
- Problem:   Every test that changes the scheme also changes the default port, so the port alone tells the two apart. If the scheme comparison were lost, a redirect from `https://host` to `http://host:443` would keep the credentials and send them in clear text. The code is correct today.
- Evidence:  Mutation 14: `origin_of(first)[1:] == origin_of(second)[1:]` passes the full `tests` folder (1603 passed, 1 skipped).
- Fix:       Add one case to `test_any_other_scheme_host_or_port_is_another_origin` in `tests/test_messages.py`:
  ```python
  "http://a.test:443",
  ```
  Checked: it passes on the unchanged module and fails on the mutant.
- Trade-off: None. Test only; `tests/test_messages.py` passes with it (39 passed).
- Test:      The added case.

## Elsewhere
None.

## Mutations
Each was run against the full `tests` folder on Python 3.14. The unmutated copy passed.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 18 | http default port 80 -> 81 | tests | caught | |
| 2 | 18 | https default port 443 -> 444 | tests | caught | |
| 3 | 22 | drop `authorization` | tests | caught | |
| 4 | 23 | drop `proxy-authorization` | tests | caught | |
| 5 | 24 | drop `cookie` | tests | caught | |
| 6 | 25 | drop `x-api-key` | tests | caught | |
| 7 | 33 | `//` prefix made required | tests | caught | |
| 8 | 33 | prefix loses the scheme: `(//)?` | tests | caught | |
| 9 | 33 | user information stops at the first `@` | tests | caught | |
| 10 | 33 | user information may cross `?` and `#` | tests | survived | Only changes what is shown for a fragment holding `@`. It hides more, never less. Not worth a test. |
| 11 | 44 | scheme prefix dropped with the user information | tests | caught | |
| 12 | 43 | query kept | tests | caught | |
| 13 | 43 | cut at `#` instead of `?` | tests | caught | |
| 14 | 53 | `same_origin` ignores the scheme | tests | survived | messages.origins-02 |
| 15 | 53 | `same_origin` ignores the port | tests | caught | |
| 16 | 53 | `same_origin` ignores the host | tests | caught | |
| 17 | 77 | scheme not lowered | tests | survived | Same behaviour: `urlsplit` already lowers the scheme. |
| 18 | 78 | host not lowered | tests | survived | `.hostname` already lowers the host. Only an IPv6 zone id would differ. |
| 19 | 78 | missing host not defaulted to `""` | tests | caught | |
| 20 | 72 | `urlsplit` `ValueError` not caught | tests | caught | |
| 21 | 75 | error shows the raw URL | tests | caught | |
| 22 | 76 | `from None` removed | tests | caught | |
| 23 | 83 | bad port takes the default port | tests | caught | |
| 24 | 83 | bad port gives an empty origin | tests | caught | |
| 25 | 85 | port 0 takes the default (`explicit or ...`) | tests | survived | Port 0 cannot be connected to, so it does not matter. |
| 26 | 85 | explicit port ignored | tests | caught | |

## Considered and kept
- `same_origin` disagreeing with `httpx2`: not found. 600,000 random URLs (about 28,000 distinct origins) gave no pair judged equal here that `httpx2` reads as different scheme, host or port, on 3.12 and 3.14. This includes the Kelvin sign, which both read as `k`.
- Hosts are compared as written: a punycode and a Unicode spelling, or a trailing dot, count as different origins. This errs on the safe side, because credentials are dropped.
- A port that is not a number gives `None`, and so does a missing port on a scheme other than http and https. So `ftp://a.test` equals `ftp://a.test:port`, though the docstring says `None` matches only another bad port. Only http and https URLs are sent, so no caller meets it.
- `CREDENTIAL_HEADERS` has four names, so a hand-set header with another name crosses origins. `docs/guides/authentication.md` says so, and `Auth.apply` is not run off the origin.
- `hide_credentials` keeps the fragment. Its contract names the query and the password only, and a signed URL carries its secret in the query.
- `__all__` lists `DEFAULT_PORTS` and `USER_INFORMATION`, which only this module uses. The package `__init__` does not re-export them, so it costs nothing.
- `same_origin` parses the base URL again on each call. `urlsplit` caches, and the path is not hot enough to matter.

## Unproven
None.
