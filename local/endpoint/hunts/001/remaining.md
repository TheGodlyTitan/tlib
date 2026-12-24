# What is left after hunt endpoint-001

Every bug, doubt and weak test that is still open, in one place, as the start
of the next sweep. Written 2026-12-24 against `endpoint-fixes` at `d18b7cb`.
Everything else in [findings.md](findings.md) is fixed, stale or rejected.
[trace.md](trace.md) follows each finding from the hunt to its fix. U-41 and U-88
were fixed the same day, and U-90 to U-92 were added.

| | Count |
|---|---|
| High | 0 |
| Medium | 10 |
| Low | 76 |
| Blocked finding | 1 |
| Doubts nobody has settled | 10 |

## How to use this

**None of the U- entries has been through a verifier.** Most were seen once by
the agent fixing something near them. "Retested" means it was run again on the
finished branch, on Python 3.12 and 3.14 or on 3.14 alone, and still happens.

1. Run `bug-hunt endpoint/src/endpoint` and give it this file as known work. It
   proves each entry and gives it an ID that `bug-fix` can work from.
2. Run `bug-fix` on the new `findings.md`.

"From" names the finding being fixed when the problem was noticed. The evidence
for U-01 to U-09 is in [original/unproven.md](original/unproven.md). An entry
marked **Documented limit** is described in the docs already. Paths such
as `engine.hops` mean `endpoint/src/endpoint/engine/hops.py`.

## Medium

- **U-67**, `engine.exchange`: **Documented limit.** A credential set on a lent
  `httpx2.Client` (its `headers=`; probably its `auth=`, not tried) is not part
  of the cache key, so two clients with different credentials sharing one store
  can get each other's answers: bob is given `{'me': 'ada'}`. The reliability
  guide says so, and to pass the credential to Endpoint or give each such client
  its own store. Listed as high at first by mistake. Work left: decide whether
  Endpoint should refuse or detect it. From engine.exchange-01. **Retested.**
- **U-01**, `messages.segments`: A backslash lets a path value reach another
  path on a Windows server, credential included.
- **U-02**, `messages.options`: An empty idempotency key makes a `POST` repeat
  with no protection. It needs a client with `IDEMPOTENCY_HEADER` set; a key
  passed as a header does the same. **Retested.**
- **U-12**, `adapters.registry`: A Pydantic dataclass inside a standard
  dataclass loses its alias: the field silently takes its default.
- **U-47**, `operations.pages`: **Documented limit**, in the pagination guide. A
  relative next link after a redirected page
  resolves against the URL requested for that page, not the one the redirect
  ended at, so it can ask for the wrong address (`/v2/p3` instead of
  `/moved/deep/p3`); `Response.links` does use the redirect's target. From
  operations.base-06.
- **U-53**, `messages.origins`: `str(request)` still shows a password that
  starts with `/`, `?` or `#` (`http://user:/SECRET@h.test/x`), and text from
  malformed URLs with no `//` authority (`user:SECRET/x@h.test/x`,
  `http:///SECRET/x@h.test/x`); related to U-13. From
  transports.httpx_messages-03. **Retested.**
- **U-57**, `engine.hops`: A 303 that turns a POST into a GET drops
  `Content-Type` but keeps a `Content-Length` the caller set, so the redirected
  GET always fails (reproduced blocking and async). From
  transports.httpx_messages-02. **Retested.**
- **U-59**, `transports.httpx_messages`: A response with a malformed header
  line raises a `TransportError` that quotes the raw line in its message and
  cause; a malformed `Set-Cookie` would probably be quoted too (not tested).
  From transports.httpx_messages-02.
- **U-65**, `errors.request`: The `RequestValidationError` docstring says such
  a request never leaves the process, but for a wrong `Content-Length` the
  server has already received the request line and the headers when it is
  raised (run against a local socket). From errors.request-01.
- **U-84**, `transports.httpx`: `Authorization` and `X-Api-Key` given as
  `HTTPXTransport(headers=...)` go to every origin, redirects included. A
  `Cookie` there no longer does. The authentication guide says credentials stay
  on the client's own origin and does not name this exception. From
  transports.sent_cookies-01. **Retested.**

## Blocked

- **adapters.generics-03** (low): a class's own type parameter defaults are
  ignored. It was fixed twice, failed its check twice and was reverted in
  `6eff4b2`. Structs, slotted and frozen dataclasses, and dataclasses decoded
  by Pydantic or msgspec do not record the type they were given, so
  `type_argument` returned the wrong model with no error. Try next: apply only
  a mounted component's own default, in `fill_response`, and keep raising for
  instances. See [the report](modules/adapters.generics.md).

## Low

### adapters

- **U-03**, `adapters.generics`: A default written as text gives dictionaries,
  not models, with no error. **Retested.**
- **U-05**, `adapters.generics`: Two generic bases: one field stays a
  dictionary, with no error.
- **U-09**, `adapters.structure`: An enum's `_missing_` lets a raw `KeyError`
  out. Any error but `ValueError` or `ArithmeticError` does the same. Includes
  U-35. **Retested.**
- **U-14**, `adapters.structure`: `convert([1], tuple[()])` returns `(1,)`,
  where Pydantic refuses it. **Retested.**
- **U-15**, `adapters.structure`: `Counter[date]` keeps text keys and gives a
  plain dictionary. **Retested.**
- **U-16**, `adapters.fields`: The default of a `*Ts` is ignored, and `class
  P[A, B = A]` used as `P[Card]` leaves `B` a dictionary.
- **U-17**, `adapters.fields`: A Protocol without `@runtime_checkable` as a
  field type raises a bare `TypeError`. **Retested.**
- **U-18**, `adapters.generics`: `fill_parameters(tuple[date, *tuple[T, ...]],
  {T: int})` drops the star.
- **U-20**, `adapters.msgspec`: A body with both a msgspec struct and a `str`
  subclass is refused. **Retested.**
- **U-21**, `adapters.msgspec`: On msgspec 0.18.4 an enum with a float value
  raises a bare `EncodeError`, and unhashable items for `set[Any]` raise
  `DefinitionError`.
- **U-24**, `adapters.pydantic`: **Documented limit**, in the docstring. On Pydantic 2.14.4 a NaN or infinity in an
  `Any` field is sent as `null`, not refused, because it looks the same as a
  null a serializer chose. From adapters.pydantic-05.
- **U-25**, `adapters.generics`: A text default that names an earlier
  parameter, `class LT[A, B = "list[A]"]` with `LT[int]` in a subclass, now
  raises `DefinitionError` even when `B` is unused. It worked before
  adapters.generics-01.
- **U-29**, `adapters.structure`: A list, set or deque subclass whose
  constructor raises something other than `TypeError` or `ValueError` lets it
  out raw. From adapters.structure-05. **Retested.**
- **U-34**, `adapters.msgspec_adapter, adapters.pydantic`: A stdlib dataclass
  whose `__post_init__` raises an `ArithmeticError`, such as `Decimal("n/a")`,
  escapes `convert` and `decode` as the raw error instead of a
  `ResponseValidationError`; `StdlibAdapter` had the same fault (structure-05).
  From adapters.structure-05. **Retested.**
- **U-73**, `adapters.fields`: An operation whose response is a `type` alias of
  itself (`type A = A`) hangs instead of raising a `DefinitionError`;
  `open_alias` probably follows it for ever (cause read, not traced). From
  mounts.mount-02.

- **U-90**, `adapters`: Converting text with a lone surrogate to anything but
  text raises a raw `UnicodeEncodeError` from `MsgspecAdapter`. Found by
  `tests/test_properties.py`, which holds it as an expected failure.
- **U-91**, `adapters, codecs.form, messages.segments`: An integer of more than
  4,300 digits raises a raw `ValueError` as a path value, in a `FormCodec` body,
  and when `StdlibAdapter` or `MsgspecAdapter` converts it to some types (bytes,
  date, an enum, a `Literal`). Found and held the same way.
- **U-92**, `adapters`: `Decimal("sNaN")` raises a raw `InvalidOperation` or
  `ValueError` when converted to a `Literal` (`StdlibAdapter`), an enum of
  numbers (`PydanticAdapter`) or `float` (`MsgspecAdapter`). Found and held the
  same way.

### auth

- **U-36**, `auth.api_key`: `ApiKeyAuth("k", Op.GTE, "query")` with an enum
  name sends `Op.GTE=k` instead of `gte=k`. From engine.requests-02.
  **Retested.**
- **U-44**, `auth.renewable`: The `refresh` docstring says its error reaches
  the caller, but under a call deadline a timeout there may arrive as
  `DeadlineExceededError`; read in the code, not run. From auth.renewable-01.

### binding

- **U-04**, `binding.generics`: A `type` alias in a generic component gives
  dictionaries, with no error.
- **U-19**, `binding.generics`: `type_argument` returns `Ts` itself for a class
  whose `*Ts` was never filled, instead of raising.
- **U-26**, `binding.hints`: On 3.14, in a component with an operation named
  `list` and a `list[int]` annotation, a nested class that shares its name with
  a module class is silently read as the module's.
- **U-27**, `binding.hints`: In the same kind of component, a `type` alias
  declared in the body is refused as a name that cannot be resolved.
- **U-28**, `binding.plan`: `plan_binding` on a `functools.partial` raises a
  bare `AttributeError`.
- **U-30**, `binding.hints`: When only a type checker can import a name in a
  decorated operation's module, a class of that name in the decorator's module
  is used silently. A class in the component's body loses to it too.

### cache

- **U-10**, `cache.sqlite`: `get` deletes an expired row by key after releasing
  the lock, so a value set in between is lost. Shown by forcing the order, and
  3,000 unforced rounds lost none.

### clients

- **U-07**, `clients.base`: An `AsyncClient` used in a second `asyncio.run`
  raises a bare `RuntimeError`.
- **U-22**, `clients.base, components.base`: `url_for` does not document the
  `DefinitionError` it can raise.
- **U-71**, `clients.checks`: The client's time limits refuse `Fraction` and
  numpy integers, which per-call options accept. From messages.options-01.
  **Retested.**

### codecs

- **U-37**, `codecs.form`: `FormCodec().encode()` called directly writes
  top-level keys as Python text (`Op.GTE=1`, `True=2`) while nested keys are
  converted; bodies sent through a client are not affected. From
  engine.requests-02. **Retested.**
- **U-46**, `codecs.xml_codec`: A `utf-7` body holding a lone surrogate puts
  that one body character into the error message (`can't encode character
  '\ud800'`). From codecs.xml_codec-01.

### components

- **U-23**, `components.base`: A `HOST` with a bad port or spaces is not
  refused, as a client's now is. **Retested.**

### engine

- **U-06**, `engine.parts`: An async file raises a bare `TypeError` after the
  request has started.
- **U-11**, `engine.requests`: A `Content-Type` set by an operation or a call
  replaces the multipart one, and the boundary is lost.
- **U-58**, `engine.hops`: A redirect to a `Location` such as `:a:b@h.test/x`
  raises a raw `ValueError` from HTTPX instead of an `EndpointError`. From
  transports.httpx_messages-03. **Retested.**
- **U-72**, `engine.exchange`: With an auth whose `apply()` gives a different
  credential each time it is called, a revalidation can store one credential's
  body under another's key (before these fixes too; needs a contrived auth).
  From engine.exchange-01.
- **U-78**, `engine.hops`: A redirected GET with a multipart reader that has
  `read` but no `seek` is sent again with the file empty, and the call
  succeeds; `redirect_request` keeps `files` and never checks
  `request.is_replayable`. From engine.parts-01.

### errors

- **U-69**, `errors.configuration`: The `ConfigurationError` docstring lists
  its causes without the new one from adapters.registry-01, an adapter with no
  `convert()`. From errors.configuration-01.

### messages

- **U-08**, `messages.addresses`: A value for a port placeholder can name
  another host.
- **U-13**, `messages.origins`: A password that starts with digits and then has
  `/`, `?` or `#`, or one in a URL with no scheme, still shows in errors.
- **U-39**, `messages.options`: A custom `Collection` in
  `RequestOptions.params` that can only be iterated once, but is not an
  `Iterator`, is used up when the options are made, so nothing is sent for it
  and no error is raised. From engine.requests-01. **Retested.**
- **U-42**, `messages.text`: A response charset of `punycode` makes `CSVCodec`
  decoding slower than the body grows (50 KB took 0.09 s, 200 KB took 0.75 s),
  so a hostile server could hold up a client; `Response.text()` and `FormCodec`
  probably behave the same but were not tested. From codecs.xml_codec-01.
- **U-43**, `messages.query`: A very deeply nested form body (about 1,000
  levels or more) still raises a bare `RecursionError` from `flatten_pairs`
  instead of a `RequestEncodingError`. A list 100,000 levels deep does the same
  in `RequestOptions` (`params`, `timeout`) and in `PydanticAdapter.convert` to
  an enum. From adapters.stdlib-02. **Retested.**
- **U-68**, `messages.lines`: `iter_lines` decodes a `punycode` or `idna` body
  piece by piece, which can give wrong text where `text()` is right, and gives
  no lines for a body that is only a cut-off UTF-8 byte order mark, which
  `text()` refuses. From messages.lines-02.
- **U-70**, `messages.options`: `RequestOptions(timeout=10**400)` is accepted
  and raises a raw `OverflowError` on a real transport; `deadline=10**400` does
  so on the mock too. From messages.options-01. **Retested.**

### mounts

- **U-66**, `mounts.declared`: A nested mount that fixes a value with no path
  text (`None`) over an already fixed one raises `RequestValidationError`
  instead of `DefinitionError`, and names neither the mount nor the parameter.
  From messages.segments-01.

### operations

- **U-45**, `operations.pages`: `QUERY_PARAMS` is not sent on pages reached
  through a link, though `docs/guides/clients.md` says it is sent with every
  request; the pagination guide and the `url_call` docstring now describe the
  present behaviour (operations.pages-01), so either those or the clients guide
  must change. From operations.pages-01.
- **U-48**, `operations.pages`: A server whose next link to itself is a
  relative path (`items/p2` from `/items/`) used to stop with `PaginationError`
  after 2 requests; it now asks for `/items/items/p2` and so on until
  `page_limit` (1000). From operations.base-06.
- **U-50**, `operations.pages`: On a walk, a header built from a one-shot
  iterator other than a generator (`map`, `iter(list)`, a file, a custom class)
  is still sent empty from page 2, as is a generator's when `next_page` returns
  new `options`; operations.base-03 fixed generators only. From
  operations.base-03.
- **U-51**, `operations.pages`: When the client's `IDEMPOTENCY_HEADER` on a
  POST walk is built from a generator, pages 2 and later now send page 1's key
  (they sent an empty one before), though the guide says a key covers the first
  page only. From operations.base-03.
- **U-74**, `operations.arguments`: Spread `bytes` such as `b"9" * 5000` or
  `b"[" * 100000` still raise a raw `ValueError` or `RecursionError`. From
  operations.arguments-02. **Retested.**
- **U-83**, `operations`: `.pages` and `.items` on a bound call report `(*args:
  P.args, **kwargs: P.kwargs)` instead of the operation's parameters, and
  `typing.get_type_hints` on them raises `NameError`. From
  operations.blocking-01.

### pagination

- **U-87**, `pagination.walk`: The `paginate` docstring says a first page named
  again is fetched once more before the walk stops; with a `limit` reached
  first it is not fetched, and if it then hands out a new token the walk
  carries on without an error. From pagination.walk-01.

### params

- **U-62**, `params.base`: A user's `Param` subclass that returns
  `Location.QUERY` without subclassing `Query` passes `check_operations`, then
  raises a bare `AssertionError` when called. From params.base-01.

### testing

- **U-31**, `testing.transport`: A `[` in a URL's user name lets a raw
  `ValueError` out of the mock transport, while the real one sends it.
- **U-32**, `testing.transport`: The mock takes a wrong `Content-Length` on a
  request with `files`; the real transport refuses it. Includes U-56.
- **U-33**, `testing.sent_headers`: `.keys()`, `.items()`, `.copy()` and
  `.pop()` of recorded headers still depend on case, so a test that a
  credential is absent from `headers.keys()` can pass wrongly. From
  testing.router-02.
- **U-54**, `testing.sendable`: The mock accepts two spellings of
  `Content-Length` with different values, keeping the last, which the real
  transport refuses. From transports.httpx_messages-02.
- **U-81**, `testing.manifest`: A `content_type` of only spaces is served as it
  is, so `media_type` is `None`, where the filename guess applied before. From
  testing.manifest-01.

### transports

- **U-55**, `transports.httpx_messages`: `Transfer-Encoding: gzip` gives a
  `TransportError` ("it is not valid HTTP"), which may be repeated although the
  request can never be sent, and the mock accepts it. From
  transports.httpx_messages-02.
- **U-60**, `transports.httpx_messages`: Over HTTP/2 a body shorter than the
  response's `content-length` escapes as a raw `h2` error, and a bad response
  `content-length` is reported as a fault of the request's body. From
  transports.httpx_messages-02.
- **U-86**, `transports.checks`: A transport class whose `send` is wrapped by a
  `*args, **kwargs` decorator is still accepted and gives the raw `TypeError`.
  From transports.checks-01.

### twin

- **U-76**, `twin`: `from asyncio.tasks import sleep` followed by `await
  sleep(1)` is accepted and becomes `sleep(1)`, a coroutine nobody awaits; only
  the module named exactly `asyncio` is refused. From twin-03.
- **U-77**, `twin`: A bytes literal is renamed silently (`x = b"mode_async"`
  becomes `b"mode"`); the check for strings covers only `str`. From twin-01.
- **U-79**, `twin`: `builtins.anext(...)`, `anext` or `aiter` passed as a value
  (`f = anext`) and `c.aclosing` under `import contextlib as c` are neither
  rewritten nor refused; the first two fail when the twin runs. From twin-02.
- **U-80**, `twin`: A deeply nested dotted `typing.Awaitable[a[b[c[d]]]]` stays
  in the twin without a refusal, because `awaited_part` matches only the bare
  name. From twin-04.

### docs

- **U-40**, `docs.reliability`: `docs/guides/reliability.md` near line 62 says
  to override `should_retry` to read an API's own signal, without saying that
  statuses in `statuses` are repeated whatever it returns, as the docstring now
  does. From retry.policy-01.
- **U-82**, `docs`: `endpoint/docs/guides/extending.md` does not say that the
  converter refuses strings, parameters and fields it would rename; only the
  `twin.py` docstring does. From twin-01.
- **U-85**, `docs`: A custom transport that wraps `HTTPXTransport` and rebuilds
  the `Request` field by field loses `is_foreign`, so the cookie would go out
  again (read from the code, not run); `docs/guides/extending.md` does not tell
  transport authors about the field. From transports.sent_cookies-01.

### tests

- **U-49**, `tests.test_transports`: Several tests failed once with "All
  connection attempts failed" when full test runs overlapped, and one
  overlapping 3.12 run hung at about 85% for 15 minutes; each passed when
  rerun, and the hanging test was not identified. Probable cause: our own
  comparison scripts used up the local ports. From operations.base-06.
- **U-52**, `tests.test_binding`: No test fails if either guard of the
  operations.base-03 fix is removed (the same `options` object in
  operations/base.py, `sent[name] is value` in operations/pages.py). From
  operations.base-03.
- **U-63**, `tests.test_transports`: No test fails if the `"illegal" not in
  text` guard in `translate_errors` is removed. From
  transports.httpx_messages-02.
- **U-64**, `tests.test_adapters`: No test fails if `if len(found) < 2: raise`
  is removed from `AdapterRegistry.encode`; it matters only for a subclass
  whose `pick_adapter` raises its own `DefinitionError`. From
  adapters.registry-02.
- **U-75**, `tests.test_binding`: No test checks that `bind` is refused on a
  child of a mount whose value is fixed. From mounts.mount-03.
- **U-89**, `tests`: `send_none` is guarded by one test, which uses only
  enum-named parameters; a mutation that ignores it for plain names passes the
  full suite. From params.query-01.

## Decisions for you

- **U-45**: should `QUERY_PARAMS` be sent on pages reached through a link? The
  clients guide says yes; the code, the pagination guide and a docstring say
  no.
- **U-48**: a server whose relative link points at itself is now followed until
  `page_limit`, 1,000 requests by default. Accept it, or stop earlier?
- **twin**: a function or parameter of your own named `aiter` or `anext` is
  renamed with no error, and then fails when it runs. The report accepted this
  for functions. Refuse both instead?
- **trail check** reports one conflict at
  `endpoint/src/endpoint/clients/base.py:161`, against the learning on merge
  helpers as client methods. The line was there before the fixes. Change it, or
  replace the learning?
- **adapters.structure-09**: you kept the `Required`/`NotRequired` code, and it
  is tested now. mypy and pyright both refuse the only form known to reach it
  in a `TypedDict`, `type R = Required[date]`. Still worth keeping?

## Doubts nobody has settled

Each with what would settle it.

- adapters.stdlib: A timing test failed once during a mutation run. Repeat it
  under load
- binding.hints: `enclosed_names` may not be needed. Search for an annotation
  that fails without it
- messages.async_stream: A closer that raises would hide the error that came
  first. Use a closer that raises. Whether HTTPX2 can really do so is the open
  part
- messages.method: `QUERY` is not repeated automatically. Read the published
  specification. Today's behavior is the cautious one
- messages.segments: `..;` is sent as it is, and Tomcat may read it as `..`.
  Would be serious. Needs Java and Tomcat, which are not installed here.
  Windows' HTTP server leaves `..;` alone
- codecs.xml_builder: Entity expansion with Expat older than 2.4.1. Would be
  serious. Both Pythons here carry 2.7
- messages.stream: Reading after `close()` on Linux. No Linux here
- transports.httpx_messages: HTTP/2 was only tried against a broken response
  (U-60). Run the suite's transport tests against an HTTP/2 server
- Tests: `test_no_header_text_breaks_reading_a_response` failed once, cause
  unknown. Repeat it alone
- messages.response-02 is fixed, but its test can only become slow (about 40
  seconds) if the fix is lost. Give it a limit that fails

## No longer open

- **U-61**, spread `bytes` raising a raw `JSONDecodeError`: fixed by
  operations.arguments-02.
- **U-38**, an enum name in `QUERY_PARAMS` sent beside a request parameter of
  the same wire name: no longer happens in any of six ways tried, probably
  since clients.base-04.
- **U-35** and **U-56** repeat U-09 and U-32.
