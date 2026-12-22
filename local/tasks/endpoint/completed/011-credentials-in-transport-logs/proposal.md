# 011: Keep credentials out of transport logs

- **Priority:** high (security)
- **Status:** proposed 2026-12-21

## Problem

`docs/guides/authentication.md:37` promises that "logs carry neither queries nor
headers". That holds for the `endpoint` logger only. `httpx` logs the full URL of
every request at INFO, under its own logger. With `ApiKeyAuth(location="query")`
and `logging.basicConfig(level=logging.INFO)`, one call to a local server logged:

```text
INFO:httpx:HTTP Request: GET http://127.0.0.1:58267/get?api_key=SECRETKEY "HTTP/1.1 200 OK"
```

INFO is a common production level, and Endpoint offers query keys as a normal
option, so an ordinary setup writes a live key to the log.

## Examples affected

[FRED](../../fred.md) is the only example that sends its key in the query. This is
still an Endpoint matter: `ApiKeyAuth(location="query")` and the transport are
Endpoint's, and so is the promise in its guide. A signed URL that an API returns
leaks the same way when it is followed.

## Proposed change

`HTTPXTransport` and `AsyncHTTPXTransport` add one `logging.Filter` to the `httpx`
logger. While an Endpoint transport is sending, which a `ContextVar` records, the
filter removes the query from the URL in the record. The method, host, path and
status stay.

It does not depend on the API or on which parameter is secret. A prototype logged
no key, and left a direct `httpx.get(...)` in the same process unchanged.

Add a test that captures every logger at DEBUG around a query-key call, in both
modes, and update the guide.

## Alternatives

- **Leave it to each example.** Everyone who uses a query key must know what `httpx`
  logs, and forgetting is silent.
- **Correct the guide only.** Honest, but the default stays unsafe.
- **Raise the `httpx` logger's level.** Also hides records from the application's own
  `httpx` use.
- **Redact only the parameter `ApiKeyAuth` names.** Keeps more of the URL, but misses
  a custom `Auth` and signed URLs.
- **Refuse query keys.** FRED accepts nothing else.

## Compatibility

- `httpx` records made during an Endpoint call lose their query. Someone debugging
  parameters can use `on_request`.
- It relies on `httpx` passing the URL as a log argument. The test will show if a
  future version stops doing so, and CI already runs the oldest supported one.

## Review

**Overall:** proceed with changes, and do it first. The leak is confirmed and the
filter works. The guide must promise less than it does now, because the filter
does not cover everything the transport can log.

Paths are relative to `endpoint/`. I tested on `httpx` 0.24.0 and 0.29.0 against a
local server.

### Recommendations

#### Filter the `httpx` logger while an Endpoint transport sends

- **Verdict:** improve
- **Reason:** I reproduced the leak on both versions. With the filter, the key was
  gone in blocking and awaited mode, and a direct `httpx` call running at the same
  time kept its query. Two details are missing:
  - `httpx` also logs a username and password held in a URL
    (`http://user:pw@host/...`). The same line can remove them.
  - `httpx` is imported only when a transport is created, so the filter should be
    added there. `Logger.addFilter` ignores a filter it already has, so one shared
    instance is enough.
- **Change:** add `src/endpoint/transports/log_filter.py`, holding the `ContextVar`,
  the filter class and a context manager. In both transports, use it around the
  `httpx` call in `send` and in `stream`. For each `httpx.URL` in the record's
  arguments, substitute `url.copy_with(query=None, userinfo=b"")`, which works on
  both versions.

#### Test every logger at DEBUG

- **Verdict:** improve
- **Reason:** the test is right for a query key, but it does not show that logs are
  clean. At DEBUG, `httpcore` logs whole response headers. With a redirect, it
  logged the `Location` query, including a signature, and it would log `Set-Cookie`
  the same way. Over HTTP/2, `hpack` also logs the headers it encodes at DEBUG; I read
  that in its source and did not run it.
- **Change:** keep the test for a query key, in both modes and for `send` and
  `stream`. Capture at the root logger. Do not filter `httpcore` or `hpack`: they are
  wire logs that someone turns on deliberately, and their format is not stable.

#### Update the guide

- **Verdict:** improve
- **Reason:** "logs carry neither queries nor headers"
  (`docs/guides/authentication.md:38`) would still be false after the filter.
- **Change:** replace it with three facts:
  - Endpoint's log, and `httpx`'s request log for Endpoint calls, carry no queries or
    headers.
  - `httpcore` and `hpack` at DEBUG can show headers and signed URLs, so leave them
    off in production.
  - A secret in the URL path is always logged. Some APIs, such as Telegram's bot API,
    put a token there.

### Required cascading changes

- `tests/`: use the loopback server, since the mock transport never reaches `httpx`.
  The oldest-version CI job then covers `httpx` 0.24.
- `CHANGELOG.md`: list it under Fixed.

### Out of scope

- `Request.__str__` (`src/endpoint/messages/request.py:102`) also keeps a username and
  password held in the URL, and it appears in Endpoint's log and error text. It is a
  one-line fix that deserves its own entry.
- Custom transports. Endpoint cannot see what they log. Add a sentence to
  `docs/guides/extending.md` if you want it stated.

### Conflicts and dependencies

- None. It touches files no other proposal changes, so it can ship alone.

### Open questions

- None.
