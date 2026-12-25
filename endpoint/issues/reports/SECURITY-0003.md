---
id: SECURITY-0003
title: "A host whose password has an unencoded slash is accepted, and the password is printed"
type: security
severity: serious
status: fixed
where: "src/endpoint/clients/checks.py:33"
symbol: "check_host"
files:
  - "src/endpoint/messages/origins.py"
  - "src/endpoint/messages/__init__.py"
  - "src/endpoint/clients/checks.py"
  - "src/endpoint/components/base.py"
  - "tests/test_client.py"
  - "tests/test_settings.py"
depends: []
after: []
known_as:
  - "HUNT-002/messages.origins-01"
question: "Refuse a client or component host that has a port or a user name and also an `@` in its path, such as `http://localhost:8080/@me`, which works today? Recommended: Yes. It has the same form as a password with an unencoded `/`, and `%40` still works in a real path. Hosts without a port or user name, such as `https://cdn.jsdelivr.net/npm/pkg@1.2.3`, stay accepted."
answer: "recommended"
note: "messages.origins-02 changes one case of test_an_at_sign_after_the_host_hides_no_more, which this report says to keep. Follow the answer to -02"
commits:
  - "6e587cfa17adb40ef2e4e3a72ebc31408863fa93"
duplicate_of: ""
---

## Problem

A password with an unencoded `/` can make the text before it look like a host and port. The client accepts such a host, prints the password in its `repr`, and puts it in the error of every call. Two hosts it does refuse are printed in the refusal.

- **Actual:** `<Client https://user:/SECRET@h.test open>`, and `GET https://user:/SECRET@h.test/x failed: getaddrinfo failed`.
- **Expected:** `ConfigurationError` without the password. `hide_credentials` promises that the password is left out and that the text "need not be a valid URL".
- **Who meets it:** Someone who puts a generated password in `host=` without encoding it, when it starts with `/`, or with digits and then `/`, or holds `@` and then `/`. A random base64 password has this form about once in 50. Such a host never works, so it shows on the first run, but by then the password is in the log or error tracker. That is weakened security in a reachable use, so `serious` on the scale, however rare.

## Evidence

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

## Cause

`user:/SECRET@h.test` and `user:12/SECRET@h.test` have the form of `host:port/path`. `USER_INFORMATION` (`endpoint/src/endpoint/messages/origins.py:33`) must leave that alone, since `https://a.test:8080/@me` is a valid URL. `check_host` (`endpoint/src/endpoint/clients/checks.py:33-48`) asks only `urlsplit`, which reads `user` as the host, so nothing refuses it.

## Context

- **Callers:** `check_host` is called at `endpoint/src/endpoint/clients/base.py:149` for both client forms. `repr(client)` is at `endpoint/src/endpoint/clients/base.py:366`.
- **Same fault elsewhere:** A component's `HOST` has its own, looser check and accepts the same text.
- **Must keep working:** Hosts with an encoded user name and password. `test_a_host_that_cannot_be_reached_is_refused` matches "not a URL", so keep those words. `test_an_at_sign_after_the_host_hides_no_more` needs `https://a.test:/x@y` shown whole, so leave `USER_INFORMATION` as it is.
- **Useful:** Known as U-13 and U-53. messages.origins-01 of hunt 001 listed these forms as still shown. A host, unlike a request URL, has no good reason for an `@` in its path, which is why the check belongs there.

Legacy HUNT-002/messages.origins-01 · local/endpoint/hunts/002/findings.md:61 · local/endpoint/hunts/002/modules/messages.origins.md:6

`endpoint/src/endpoint/clients/checks.py:33`, `check_host`; `endpoint/src/endpoint/components/base.py:92`, `BaseComponent.__init_subclass__`; `endpoint/src/endpoint/messages/origins.py:44`, `hide_credentials`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 6e587cf.

HUNT-001/U-13 · remaining.md:230 · **U-13**, `messages.origins`: A password that starts with digits and then has `/`, `?` or `#`, or one in a URL with no scheme, still shows in errors.

HUNT-001/U-53 · remaining.md:54 · **U-53**, `messages.origins`: `str(request)` still shows a password that starts with `/`, `?` or `#` (`http://user:/SECRET@h.test/x`), and text from malformed URLs with no `//` authority (`user:SECRET/x@h.test/x`, `http:///SECRET/x@h.test/x`); related to U-13. From transports.httpx_messages-03. **Retested.**

## Fix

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

## Test

Add the five hosts to `test_a_host_that_cannot_be_reached_is_refused` in `endpoint/tests/test_client.py` (it asserts that `SEC` is not in the error), and a component `HOST` case to `endpoint/tests/test_settings.py`. Add `https://a.test/pkg@1.2` and `https://a.test:80/%40me` to `test_a_host_that_can_be_sent_stays_accepted`.

## Verified

Reproduced on 3.12 and 3.14. Severity raised from `medium`: the scale counts any reachable use that weakens security, and the error reaches logs. The first fix refused every host with an `@` in its path, which breaks real base URLs, so the check, the Question and the tests are now narrower. Its search for `//` also missed `user:SECRET//x@h.test`. The new check refuses all five hosts and six more forms, except the token alone, and the Minor entry holds.
