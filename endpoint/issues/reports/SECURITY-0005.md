---
id: SECURITY-0005
title: "A path value that a server reads as `..` can reach another resource"
type: security
severity: serious
status: fixed
where: "src/endpoint/messages/segments.py:49"
symbol: "encode_segment"
files:
  - "src/endpoint/messages/segments.py"
  - "tests/test_core.py"
  - "tests/test_properties.py"
  - "docs/operations.md"
depends: []
after: []
known_as:
  - "HUNT-002/messages.segments-01"
question: "Refuse path values with a `.` or `..` part next to a backslash, or followed by a trailing space, `;`, `?` or `#`, though a server that keeps them as text accepts them today? Recommended: Yes. As an identifier such text is rare, and Endpoint cannot tell which server will climb. The `;` part rests on reading Tomcat's source, not on a run."
answer: "recommended"
note: ""
commits:
  - "f2ac8693f8c8b1caacf1fcf6f4047ac165e607ad"
duplicate_of: ""
---

## Problem

`encode_segment` refuses `../admin`, because a server that decodes the path would read it as another path. It lets through other text that a server reads as `..`: `..\admin`, `..?x`, `..#x` and `..` with a trailing space. .NET's `HttpListener` climbs on each, with the client's credential on the request.

- **Actual:** `..\admin` for `/v1/files/{name}` is served as `/v1/admin`, signed with the client's token.
- **Expected:** `RequestValidationError`, as for `../admin`. The docstring of `encode_segment` gives the reason: "A server that decodes the path would read one as another path."
- **Who meets it:** Any operation or `request` with a path placeholder filled from a user's text, against an API served by .NET's `HttpListener`. Shown on a real one, .NET Framework 4 on Windows 11. Unusual input, but it lets a user aim the client's credential, so `serious` on the scale. IIS and ASP.NET Core were not tried.

## Evidence

Server, `srv.ps1`, run with `powershell -NoProfile -File srv.ps1`. It answers 20 requests, then stops:

```powershell
$l=New-Object Net.HttpListener; $l.Prefixes.Add("http://localhost:18473/"); $l.Start()
for($i=0;$i -lt 20;$i++){ $c=$l.GetContext(); $o="raw "+$c.Request.RawUrl+" | resource "+$c.Request.Url.AbsolutePath+" | "+$c.Request.Headers["Authorization"]; $b=[Text.Encoding]::UTF8.GetBytes(('{"seen":"'+$o.Replace('\','\\')+'"}')); $c.Response.OutputStream.Write($b,0,$b.Length); $c.Response.Close() }
$l.Stop()
```

Client:

```python
from endpoint import Client, BearerAuth, EndpointError
with Client(host="http://localhost:18473", auth=BearerAuth("KEY")) as api:
    for name in ("report.txt", "../admin", "..\\admin", "..\\..\\admin", ".. ", "..?x", "..#x", "a\\b", "..%5Cadmin", "..;", "..;\\admin"):
        try:
            print(repr(name), api.request("GET", "/v1/files/{name}", dict, path_params={"name": name})["seen"])
        except EndpointError as e: print(repr(name), type(e).__name__, str(e)[:80])
```

```text
'report.txt' raw /v1/files/report.txt | resource /v1/files/report.txt | Bearer KEY
'../admin' RequestValidationError 'name' cannot be sent: '../admin' is not a path value: it is empty, '.' or '..',
'..\\admin' raw /v1/files/..%5Cadmin | resource /v1/admin | Bearer KEY
'..\\..\\admin' raw /v1/files/..%5C..%5Cadmin | resource /admin | Bearer KEY
'.. ' raw /v1/files/..%20 | resource /v1/ | Bearer KEY
'..?x' raw /v1/files/..%3Fx | resource /v1/ | Bearer KEY
'..#x' raw /v1/files/..%23x | resource /v1/ | Bearer KEY
'a\\b' raw /v1/files/a%5Cb | resource /v1/files/a/b | Bearer KEY
'..%5Cadmin' raw /v1/files/..%255Cadmin | resource /v1/files/..%5Cadmin | Bearer KEY
'..;' raw /v1/files/..; | resource /v1/files/..; | Bearer KEY
'..;\\admin' raw /v1/files/..;%5Cadmin | resource /v1/files/..;/admin | Bearer KEY
```

Same output on Python 3.12.10 and 3.14.3, httpx2 2.18.1, Windows 11. `..;` is unchanged here: only Tomcat is thought to climb on it, see Context.

## Cause

`endpoint/src/endpoint/messages/segments.py:49` splits the text on `/` only, and compares each part exactly with `.` and `..`. `quote` at line 55 then writes `\`, `?`, `#` and a space as `%5C`, `%3F`, `%23` and `%20`. The server decodes them before it resolves the dots: a backslash becomes a slash, `?` and `#` end the path, and a trailing space is dropped.

## Context

- **Callers:** `endpoint/src/endpoint/messages/template.py:176` (`PathTemplate.render`, every path, blocking and async), `endpoint/src/endpoint/operations/base.py:467` (`written`, falls back to `repr` on a refusal), and `same_segment` and `check_fixed` in the same file.
- **Same fault elsewhere:** None. All path values go through this one function.
- **Must keep working:** `a\b`, `C:\dir\` and `\\server\share` are still sent: refuse only dots there, not empty parts. `...`, `..a`, `a..`, `v1;x=..`, `a?b` and the literal text `..%5Cadmin` (sent as `..%255C`, which did not climb) are still sent too. A placeholder that takes several segments, such as `a/b`, keeps today's rule, empty parts included. `test_any_text_is_one_segment_that_reads_back_or_is_refused` in `test_properties.py` repeats the old rule and must follow the new one, or Hypothesis may find the difference.
- **Useful:** Known as U-01. The fix also refuses `..;`, a doubt left by hunt 001. This part was only read in Tomcat's source and never run, since there is no Java here: `postParseRequest` in https://raw.githubusercontent.com/apache/tomcat/main/java/org/apache/catalina/connector/CoyoteAdapter.java strips path parameters, decodes, then normalizes, so `/a/b/..;` should become `/a/`, unless `rejectSuspiciousURIs` is on (off by default).

Legacy HUNT-002/messages.segments-01 · local/endpoint/hunts/002/findings.md:63 · local/endpoint/hunts/002/modules/messages.segments.md:6

`endpoint/src/endpoint/messages/segments.py:49`, `encode_segment`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits f2ac869.

HUNT-001/U-01 · remaining.md:41 · **U-01**, `messages.segments`: A backslash lets a path value reach another path on a Windows server, credential included.

## Fix

Match every form in the one place that decides. This replaces `UNSAFE_PARTS`, which nothing else uses. Update the docstring, and the list of refused path values at `endpoint/docs/operations.md:254`.

```python
CLIMBS = re.compile(r"(?:^|[/\\])\.\.?\s*(?:[/\\;?#]|$)")
"""Matches a part that is ``.`` or ``..``, or that a server may read as one.

Some read a backslash as a slash, drop a trailing space, or decode the text
before they cut it at a ``;``, ``?`` or ``#``.
"""

# in encode_segment
if "" in text.split("/") or CLIMBS.search(text):
    raise RequestValidationError(
        f"{text!r} is not a path value: it is empty, '.' or '..', or has "
        f"such a part between slashes or backslashes",
    )
```

- **Tried:** Yes, together with the other fixes of this area. About 12,000 values made of dots, slashes, backslashes, spaces, `;`, `?`, `#` and `a` were sent to the listener, and none left `/v1/files/`. The full suite passes on 3.12 and 3.14; ruff, mypy and pyright are clean.
- **Behavior changes:** The values named in Question raise `RequestValidationError` before sending, also where the server would have kept them as text.
- **Trade-offs:** `a\b` still reads as two segments on such a server, as `a/b` does, but it cannot climb.
- **Rejected:** Refusing every backslash: it breaks identifiers such as `DOMAIN\user`. Splitting on backslashes only: `..?x`, `..#x` and `..` with a trailing space still climb.

## Test

In `endpoint/tests/test_core.py`, parametrized: `encode_segment` raises for `..\admin`, `a\..\b`, `a/..\b`, `.\a`, `..;`, `..;v=1`, `..?`, `..#x` and `..` with a trailing space; and `a\b`, `C:\dir\`, `...`, `..a`, `a..` and `v1;x=..` read back unchanged. In the property test, follow the new rule and add `@example` for `..\a`, `..;` and `..` with a trailing space.

## Verified

Reproduced against a real `HttpListener` on loopback, on 3.12 and 3.14. Sending every short mix of the special characters showed that `..?x`, `..#x` and `..` with a trailing space climb as well, and the first fix let them through. Title, Problem, Evidence, Cause and Fix now cover them. Added the Question, since values some servers accept today would be refused, and `endpoint/docs/operations.md`. Read Tomcat's source again: the `..;` path is as described, but not run.
