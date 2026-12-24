# Module: messages.origins

- Stage: verified
- File: endpoint/src/endpoint/messages/origins.py

## messages.origins-01: A host whose password has an unencoded slash is accepted, and the password is printed

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/clients/checks.py:33`, `check_host`; `endpoint/src/endpoint/components/base.py:92`, `BaseComponent.__init_subclass__`; `endpoint/src/endpoint/messages/origins.py:44`, `hide_credentials`
- Files: `endpoint/src/endpoint/messages/origins.py`, `endpoint/src/endpoint/messages/__init__.py`, `endpoint/src/endpoint/clients/checks.py`, `endpoint/src/endpoint/components/base.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_settings.py`
- Depends: none
- After: none
- Question: Refuse a client or component host that has a port or a user name and also an `@` in its path, such as `http://localhost:8080/@me`, which works today? Recommended: Yes. It has the same form as a password with an unencoded `/`, and `%40` still works in a real path. Hosts without a port or user name, such as `https://cdn.jsdelivr.net/npm/pkg@1.2.3`, stay accepted.
- Note: none
- Verdict: confirmed

### Problem

A password with an unencoded `/` can make the text before it look like a host and port. The client accepts such a host, prints the password in its `repr`, and puts it in the error of every call. Two hosts it does refuse are printed in the refusal.

- **Actual:** `<Client https://user:/SECRET@h.test open>`, and `GET https://user:/SECRET@h.test/x failed: getaddrinfo failed`.
- **Expected:** `ConfigurationError` without the password. `hide_credentials` promises that the password is left out and that the text "need not be a valid URL".
- **Who meets it:** Someone who puts a generated password in `host=` without encoding it, when it starts with `/`, or with digits and then `/`, or holds `@` and then `/`. A random base64 password has this form about once in 50. Such a host never works, so it shows on the first run, but by then the password is in the log or error tracker. That is weakened security in a reachable use, so `serious` on the scale, however rare.

### Evidence

```python
from endpoint import Client, ConfigurationError, Resource
from endpoint.messages import Request

for host in (
    "https://user:/SECRET@h.test", "https://user:12/SECRET@h.test",
    "https://u:p@ss/SECRET@h.test", "user:SECRET/x@h.test",
    "https:///SECRET/x@h.test",
):
    try:
        print("accepted ", Client(host=host, timeout=2))
    except ConfigurationError as error:
        print("refused  ", error)
print("component", type("R", (Resource,), {"HOST": "https://user:/SECRET@h.test"}).HOST)
print("request  ", Request("GET", "http://user:/SECRET@h.test/x"))
```

```text
accepted  <Client https://user:/SECRET@h.test open>
accepted  <Client https://user:12/SECRET@h.test open>
accepted  <Client https://ss/SECRET@h.test open>
refused   host 'user:SECRET/x@h.test' is not a URL such as https://api.example.com
refused   host 'https:///SECRET/x@h.test' is not a URL such as https://api.example.com
component https://user:/SECRET@h.test
request   GET http://user:/SECRET@h.test/x
```

Same on Python 3.12.10 and 3.14.3. A call on the first host raises `TransportError: GET https://user:/SECRET@h.test/x failed: [Errno 11001] getaddrinfo failed`.

### Cause

`user:/SECRET@h.test` and `user:12/SECRET@h.test` have the form of `host:port/path`. `USER_INFORMATION` (`endpoint/src/endpoint/messages/origins.py:33`) must leave that alone, since `https://a.test:8080/@me` is a valid URL. `check_host` (`endpoint/src/endpoint/clients/checks.py:33-48`) asks only `urlsplit`, which reads `user` as the host, so nothing refuses it.

### Context

- **Callers:** `check_host` is called at `endpoint/src/endpoint/clients/base.py:149` for both client forms. `repr(client)` is at `endpoint/src/endpoint/clients/base.py:366`.
- **Same fault elsewhere:** A component's `HOST` has its own, looser check and accepts the same text.
- **Must keep working:** Hosts with an encoded user name and password. `test_a_host_that_cannot_be_reached_is_refused` matches "not a URL", so keep those words. `test_an_at_sign_after_the_host_hides_no_more` needs `https://a.test:/x@y` shown whole, so leave `USER_INFORMATION` as it is.
- **Useful:** Known as U-13 and U-53. messages.origins-01 of hunt 001 listed these forms as still shown. A host, unlike a request URL, has no good reason for an `@` in its path, which is why the check belongs there.

### Fix

Refuse the host before anything prints it, and do not quote it. Only a host whose address has a `:` or an `@`, or is empty, can be such a password.

```python
# messages/origins.py, exported from messages/__init__.py
def has_late_password(host: str) -> bool:
    """Return whether a host may hold a password with an unencoded ``/``.

    There, what comes before the slash reads as a host and port, and an
    ``@`` follows. ``http://a.test:8080/@me`` has the same form.
    """
    address     = re.sub("^[^/?#@:]*://", "", host)
    name, *rest = re.split("[/?#]", address, maxsplit=1)
    return "@" in "".join(rest) and (not name or ":" in name or "@" in name)

# clients/checks.py, first in check_host; the same in components/base.py
if has_late_password(host):
    raise ConfigurationError(
        "host is not a URL such as https://api.example.com: it has an "
        "'@' after a '/'; percent-encode the user name and password, or "
        "write %40 in the path",
    )
```

- **Tried:** Yes: all five hosts and the component are refused with no password shown; `https://a.test/@me` and `https://a.test:8080/%40me` are still accepted. The full suite passes on 3.12 and 3.14; ruff, mypy and pyright are clean.
- **Behavior changes:** A host with a port, a user name or an IPv6 address, and a literal `@` in its path, raises `ConfigurationError`, for a component when its class is defined.
- **Trade-offs:** A complete URL given to `request`, or a `Request` made by hand, still shows such a password. See Minor. So does a host with a token alone before the slash (`https://TOKEN/x@h.test`), which cannot be told from `https://a.test/pkg@1.2`.
- **Rejected:** Refusing every host with an `@` in its path: it breaks bases such as `https://cdn.jsdelivr.net/npm/pkg@1.2.3`, which work today. Hiding more in `hide_credentials`: it would print `https://me` for the valid `https://a.test:8080/@me`.

### Test

Add the five hosts to `test_a_host_that_cannot_be_reached_is_refused` in `endpoint/tests/test_client.py` (it asserts that `SEC` is not in the error), and a component `HOST` case to `endpoint/tests/test_settings.py`. Add `https://a.test/pkg@1.2` and `https://a.test:80/%40me` to `test_a_host_that_can_be_sent_stays_accepted`.

### Verified

Reproduced on 3.12 and 3.14. Severity raised from `medium`: the scale counts any reachable use that weakens security, and the error reaches logs. The first fix refused every host with an `@` in its path, which breaks real base URLs, so the check, the Question and the tests are now narrower. Its search for `//` also missed `user:SECRET//x@h.test`. The new check refuses all five hosts and six more forms, except the token alone, and the Minor entry holds.

## messages.origins-02: A password with an unencoded `/`, in a complete address given to a call, is printed in errors and logs

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/messages/origins.py:44`, `hide_credentials`
- Files: `endpoint/src/endpoint/messages/origins.py`, `endpoint/tests/test_messages.py`
- Depends: none
- After: messages.origins-01
- Question: Show only `http://...` in errors and logs for an address that has a port, a user name or an IPv6 host, and also an `@` in its path? Today it is shown whole, and with it a password that has an unencoded `/`. Hiding it means an error about a valid address such as `http://localhost:8080/@me` no longer says where the request went, and one test that asks for it must change; leaving it keeps such passwords in logs. Recommended: hide it, since a leaked password costs more than a vaguer error, and no request changes
- Note: none
- Verdict: confirmed

### Problem

A caller gives `request` a complete address with a password in it, and the password holds a `/` that was not percent-encoded.

- **Actual:** the call fails, and its error shows the password. Logs show it too, since both use `str(request)`.
- **Expected:** it is hidden, as in the first line of the output.
- **Who meets it:** someone whose password starts with `/`, or with digits and then `/`. The call never works, but by then the password is in the log. messages.origins-01 is the same fault for a client's host, and its fix does not reach a call.

### Evidence

```python
import httpx2
from endpoint import Client, Request
from endpoint.transports import HTTPXTransport

def unreachable(request):  # what the network does with a host named "user"
    raise httpx2.ConnectError("getaddrinfo failed")

for url in (
    "http://user:SECRET@h.test/x",
    "http://user:/SECRET@h.test/x",
    "http://user:12/SECRET@h.test/x",
    "http:///SECRET/x@h.test/x",
):
    wire = HTTPXTransport(transport=httpx2.MockTransport(unreachable))
    try: Client("https://api.test", transport=wire).request("GET", url, None)
    except Exception as exc: print(type(exc).__name__, "|", exc)

print(Request("GET", "user:SECRET/x@h.test/x"))
```

```text
TransportError | GET http://h.test/x failed: getaddrinfo failed
TransportError | GET http://user:/SECRET@h.test/x failed: getaddrinfo failed
TransportError | GET http://user:12/SECRET@h.test/x failed: getaddrinfo failed
TransportError | GET http:///SECRET/x@h.test/x failed: getaddrinfo failed
GET user:SECRET/x@h.test/x
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`hide_credentials` takes what stands before `@` and the first `/` as the credentials. Here the `/` comes first, so what follows is read as a path: `http://user:/SECRET@h.test` has the form of `http://a.test:80/@me`.

### Context

- **Callers:** `messages/request.py:127`, `engine/requests.py:237`, `messages/template.py` and others
- **Same fault elsewhere:** none
- **Must keep working:** a request to `http://host:80/@name` is still sent; only what errors show changes. `https://a.test/@me`, `https://a.test:80/x?e=a@b` and a relative path such as `/@me` are still shown
- **Useful:** `hide_credentials` already shows only the scheme where it cannot tell a password from a query. `test_an_at_sign_after_the_host_hides_no_more` in `endpoint/tests/test_messages.py` asks today for `https://a.test:/x@y` to be shown whole, and messages.origins-01 says to keep that, so this fix goes after it

### Fix

Show only the scheme where the text before the first `/` could be a user name and the start of a password.

```python
LATE_PASSWORD = re.compile(
    r"^((?:[^/?#@:]*:)?//)(?:[^/?#]*[:@][^/?#]*)?/[^?#]*@",
)
"""Matches a URL whose path holds an ``@`` that may end a password."""

    # first in hide_credentials
    unsure = LATE_PASSWORD.match(url)
    if unsure:
        return unsure[1] + "..."
```

- **Tried:** yes: the four addresses show no `SECRET`, and only the test named under Context fails
- **Behavior changes:** errors, logs and `repr` show `http://...` for an address with a port, a user name or an IPv6 host, and an `@` in its path
- **Trade-offs:** an error about `http://localhost:8080/@me` no longer says where it went. The last line of the script stays as it is: with no scheme it reads as a relative path, and only a hand-made `Request` can hold it
- **Rejected:** refusing such an address in a call, as messages.origins-01 does for a host: it would stop real requests to `http://localhost:8080/@me`

### Test

In `endpoint/tests/test_messages.py`: add the second, third and fourth addresses to `test_a_credential_in_a_malformed_url_is_hidden`, and change the first case of `test_an_at_sign_after_the_host_hides_no_more` to `https://...`.

### Verified

- Rewrote the script to go through a client, and ran it on 3.14.3, on 3.12.10 and with the oldest dependencies: the output is as shown.
- Severity raised from `low` to `serious`, as for messages.origins-01: it is the same password in the same form, given to a call and not to the client, and the table puts any reachable use that weakens security there, however rare. The problem had said only a hand-made `Request` meets it, which is wrong.
- Nobody had tried a fix, and there was only a comment. Wrote one and tried it: the first four addresses show no `SECRET`. The full suite on 3.14 and 3.12 fails only the case of `test_an_at_sign_after_the_host_hides_no_more` that the question is about. With the oldest dependencies the examples `stripe` and `congress` fail too, with or without the fix. ruff and mypy are clean.
- Changed: title, severity, problem, evidence, cause, fix, test and the question, whose recommendation is now to hide it.

## messages.origins-03: A long hostile link or redirect takes seconds to be refused

- Severity: medium
- Type: security
- Where: `endpoint/src/endpoint/messages/origins.py:35`, `USER_INFORMATION`
- Files: `endpoint/src/endpoint/messages/origins.py`, `endpoint/tests/test_messages.py`
- Depends: none
- After: messages.origins-02
- Question: none
- Note: Keep the lookahead's end, `[^/?#&=]*(?:[/?#]|$)`, the same as the one after `[^@]*@`; if they differ, the text shown changes or the slowness returns.
- Verdict: confirmed

### Problem

An API returns a link, or a redirect, to `http://` and thousands of colons. The call fails as it should, but writing its error takes time that grows with the square of the address's length.

- **Actual:** a 20 KB address holds the CPU for about 3 seconds, with `deadline=1`.
- **Expected:** the call fails at once. `follow_call` says "a response body is data and may name any host it likes".
- **Who meets it:** a client whose API is hostile or taken over, in three places: `client.follow`, as in `examples/nws/client.py`; `.pages()` with a `next_page` that returns a URL, as `next_link` in `examples/congress/pagination.py`; and a redirect, where `MAX_REDIRECTS` is set. In async mode nothing else runs meanwhile. The deadline is silently ignored, so medium, as for messages.text-01. No ordinary server sends it, so not high; nothing is lost and no secret leaves, so not serious.

### Evidence

```python
import time, httpx2
from endpoint import Client, EndpointError
from endpoint.transports import HTTPXTransport

class API(Client):
    MAX_REDIRECTS = 1

def server(request):
    if request.url.path == "/moved":
        return httpx2.Response(302, headers={"Location": link + "@a=b/"})
    if request.url.path == "/items":  # its link to the next page is hostile
        return httpx2.Response(200, json={"next": link})
    raise httpx2.ConnectError("no such host")

def timed(name, call):
    started = time.perf_counter()
    try: call()
    except EndpointError as exc:
        print(f"{size:6} colons, {name}: {time.perf_counter() - started:5.2f} s, {type(exc).__name__}")

for size in (5_000, 10_000, 20_000):
    link = "http://" + ":" * size
    api  = API("https://api.test", transport=HTTPXTransport(transport=httpx2.MockTransport(server)), deadline=1)
    page = api.request("GET", "/items", dict)
    timed("follow  ", lambda: api.follow(page["next"], dict))
    timed("redirect", lambda: api.request("GET", "/moved", dict))
```

```text
  5000 colons, follow  :  0.20 s, RequestValidationError
  5000 colons, redirect:  0.21 s, TransportError
 10000 colons, follow  :  0.80 s, RequestValidationError
 10000 colons, redirect:  0.84 s, TransportError
 20000 colons, follow  :  3.11 s, RequestValidationError
 20000 colons, redirect:  3.83 s, DeadlineExceededError
```

Python 3.14 with httpx2 2.18.1. At 20,000 colons, 3.12 takes 3.09 and 2.91 s, and the oldest dependencies 2.97 and 3.04 s. There the redirect of 10,000 colons also passes the deadline.

### Cause

- The request fails, and its error writes `str(request)`, which calls `hide_credentials`. That runs `USER_INFORMATION` twice, in `match` and in `sub`.
- `USER_INFORMATION` looks for `:` and then `[^@]*@`. With no `@`, or one the next part refuses, it goes back to each earlier colon and reads the rest of the text again.

### Context

- **Callers:** `Request.__str__`, which every transport error and debug log uses, `origin_of`, `follow_call`, `fill_address`, `PathTemplate`, `check_host`, `BaseComponent.__init_subclass__`, `BaseClient.__repr__` and the test router. A server's text reaches the first three. `fill_address` also uses `USER_INFORMATION.match` directly, and needs where it ends
- **Redirects:** `redirect_request` does not follow a port that is not a number, so colons alone are not slow there. With `@a=b/` after them they are a user name and password, and the redirect is followed
- **Same fault elsewhere:** none. `LATE_PASSWORD` in the same file reads the text once and is not slow
- **Must keep working:** every text `hide_credentials` gives today, which the tests in `endpoint/tests/test_messages.py` cover in part
- **Useful:** the first `@` is the same whichever colon the search starts from, so it needs to be found only once

### Fix

Look for the `@` once, before the colons are tried. Only the first line of the pattern changes, into these:

```python
    # The first "@" is looked for once here, not again after each ":".
    r"^(?:([^/?#@:]*:/+|[^/?#@]*//)(?=[^/?#@\[]*:)"
    r"(?=[^@]*@[^/?#&=]*(?:[/?#]|$))"
    # the rest of the pattern is unchanged
```

- **Tried:** yes, on top of messages.origins-02: every line of the script prints 0.01 s or less on 3.14, 3.12 and the oldest dependencies. The text shown, and where the pattern ends, are the same as before for 532,860 generated texts. The full suite passes on 3.14 and 3.12; ruff, mypy, pyright and the docstring check are clean.
- **Behavior changes:** none but the time
- **Trade-offs:** none
- **Rejected:** returning early where the text has no `@`: one in the query, as in `http://:::?a@b=c`, is still slow

### Test

In `endpoint/tests/test_messages.py`: `hide_credentials("http://" + ":" * 50_000 + tail)` for the tails nothing, `?a@b=c` and `@a=b/`, each in under a second of `time.process_time()`. All three fail without the fix, taking 36 s together.

### Verified

- Reproduced on 3.14, 3.12 and with the oldest dependencies. `.pages()` was run too: 0.5 s for 8,000 colons. An async `follow` of 8,000 colons stopped every other task for 0.5 s.
- The report said a redirect is not slow. It is, with `@a=b/` after the colons, so the title, problem, script and Context now cover it.
- Other shapes: 21 repeated pieces, among them `/`, `@`, `[`, `=`, `&`, `?`, `:1`, `:a` and `:@`, with 11 beginnings and 12 ends, about 3,000 characters each. Only `:`, `:1` and `:a` are slow today. With the fix nothing takes over 2 ms, and `LATE_PASSWORD` never did.
- Same text: every text of up to five characters from `a:/@?1=[` and a line break, with and without `http://`, and 400,000 random ones from 25 pieces of real URLs, on all three environments. No difference.
- The full suite with the fix and the test: 3219 passed on 3.14, 3211 on 3.12. With the oldest dependencies the examples `stripe` and `congress` fail, the same with and without the fix.
- Severity kept, now with its reason. `After` and the third test case are new.

## Checked

- Every problem looked at here became a finding or proved wrong.
