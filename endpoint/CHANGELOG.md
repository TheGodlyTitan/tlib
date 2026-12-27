# Changelog

## 0.1.0 (unreleased)

Not published. Changes since the first pre-alpha state:

### Changed, and may break existing code

- A deadline ends a call whose response is still arriving, with
  `DeadlineExceededError`. It only shortened each read before, so a slow server
  could hold a call for many times its deadline. An awaited call ends at once,
  with any transport, and a blocking one within one network wait.
- `Request.content` may be a file or an iterator, where the caller passed one. A
  transport or an `apply` that reads it has to allow for that.
- `mount_name` is a reserved name on a component, and `check_awaited` on a
  client. `check_cache` is free again.
- `Request.params` and `RecordedCall.query` are typed as holding `bytes` too,
  which a query value may be. They were typed as text alone.
- `PydanticAdapter()` and `MsgspecAdapter()` raise `ConfigurationError` where
  their library is missing, naming the extra to install. `PydanticAdapter`
  raised `ModuleNotFoundError`, and `MsgspecAdapter` did so at its first use.
- The `repr` of a `Response` leaves out its headers and body, and that of a
  `Runtime` its host, headers and parameters.
- `request("get", ...)` sends and records `GET`. HTTPX already sent it so, but
  Endpoint did not cache it or follow its redirects.
- A client that names no `ADAPTER` uses `StdlibAdapter`, so annotations are
  honoured. It returned dictionaries before; set `ADAPTER = DictAdapter` to
  keep that.
- `cache=` now revalidates `GET` responses by `ETag`. It was accepted and
  ignored before.
- `media_type=` on an operation is sent as `Accept` and enforced. It was
  stored and ignored before.
- Malformed JSON raises `ResponseDecodingError`, not
  `ResponseValidationError`.
- A value fixed by a mount can no longer be overridden by `bind` or an
  argument, `request(path_params=...)` included.
- `ERRORS` and `AUTH` on a component now reach its children, as documented.
- An argument replaces a client default query parameter of the same name
  instead of being sent beside it.
- A string or number in a multipart body is sent as a field, not a file.
- An operation with no `response=`, no return annotation and no component
  `MODEL` raises `DefinitionError`. It returned `None` and discarded the body
  before; annotate it `-> None` to keep that.
- `media_type=` is enforced on a stream too. A stream labelled as another type
  is closed and raises `ResponseDecodingError`.
- A status error's text ends with the API's explanation where the client
  defines `error_message`.
- A retry policy also repeats a status that `ERRORS` reads as a
  `RateLimitError`. Only 429 was repeated before.
- A client subclass's `HEADERS`, `QUERY_PARAMS` and `CODECS` add to its
  parent's, as `ERRORS` did. They replaced them before, so `HEADERS = {}` no
  longer clears what a parent declares.
- `httpx2` replaces `httpx`, which is no longer installed. A session passed to
  `HTTPXTransport` or `AsyncHTTPXTransport`, or a `MockTransport` used in tests,
  must come from `httpx2`. `Response.raw` is an `httpx2` response, the request
  log is named `httpx2`, and certificates are checked against the operating
  system's list instead of `certifi`'s.
- `HTTPXTransport` and `AsyncHTTPXTransport` raise `ConfigurationError` for a
  client that is not `httpx2`'s own. Its log could show a query API key.
- `Client.follow_request` is removed. Use `follow` or `request`.
- `OpMethod` is renamed `HTTPMethod`. Its members are unchanged.
- `@operation` serves both modes and takes its own from the component it is on.
  `async_operation` and `AsyncOperation` are removed: write `operation` and
  `Operation` instead. `AsyncDeclarator` is renamed `Declarator`.
- `async def` under `@operation` on a blocking component raises
  `DefinitionError`. It was accepted, and its call returned a plain value typed
  as a coroutine.
- A component mounted where calls run in the other mode raises
  `DefinitionError`. It failed inside the call before.

- Endpoint's own transports keep no cookies. HTTPX kept every one a server set,
  and the cache key did not include them, so two logins sharing a store could
  read each other's pages. To keep cookies, pass your own `httpx2` client.
- A response to a request that carried a cookie Endpoint did not choose is not
  cached, and no stored body answers it.
- Endpoint's requests ignore `follow_redirects` on an `httpx2` client. HTTPX
  carried `X-Api-Key` to another origin. Set `MAX_REDIRECTS` instead.
- A path value that is empty, `.` or `..`, or has such a part between slashes,
  raises `RequestValidationError`. `remove("")` was sent to the collection. A
  URL used as an identifier is refused too, for its `//`.
- A header that is not valid HTTP raises `RequestValidationError`, and is not
  retried. It raised `TransportError`.
- `RetryPolicy` refuses a negative, infinite or NaN `base_delay` or `max_delay`
  with `ConfigurationError`. `RetryBudget` does the same for its two numbers.
- A trailing slash in a path is sent as written. It was removed, so an API
  requiring one could not be called. Remove it from any path that should not
  have it.
- `RequestOptions(timeout=None)` and `deadline=None` turn the client's off for
  that call. `None` meant the client's; leave the setting out for that.
- A client refuses a setting that could never work when it is made: a host that
  is not an `http` URL, an `ERRORS` key that is not an integer, credentials or an
  adapter of the wrong kind, a time limit that is not positive, and a name in
  `bound` that no path has.
- An operation declared on a client, or a declaration taking a name Endpoint
  uses itself, such as `bind` or `host`, raises `DefinitionError`.
- A mount named `request` or `follow` on a client, and an operation or mount
  named `request` on a component, raise `DefinitionError`. Each replaced the
  method of that name.
- `Namespace` is `Resource`, `AsyncNamespace` is `AsyncResource`, and
  `@namespace` and `@resource` are `@mount`, which places a component on a
  client or on another component. `Mount` takes no `kind`. A mount on a mixin
  may not use a name Endpoint keeps on a client or on a component, such as
  `host` or `bind`.
- A parameter annotation that cannot be resolved raises `DefinitionError`. The
  parameter was sent in the query, request options included.
- Two parameters with one wire name, a union holding two markers, and a loose
  brace in a path raise `DefinitionError`.
- A mount fixing a value already bound to another raises `DefinitionError`.
- `bind` refuses a parameter only an overridden operation named.
- A value with no text form, such as `bytes`, a `None` in a list or a list in a
  path, raises `RequestValidationError`. Its `repr` was sent.
- `Path(encoder=)` applies to bound values too.
- A keyword-only argument given by position is refused.
- `url_for` and `request` treat a complete URL alike, and refuse unknown path
  values. `follow` reads a relative URL from the client's host.
- A body that no codec writes raises `RequestEncodingError`. It was sent as JSON.
- `Request.files` is a tuple of pairs, so that a name may repeat. A multipart
  value that cannot be sent raises `RequestEncodingError`.
- `Request.headers` is read-only, and a header that is not text is refused.
- `Result` alone and `Result[Stream]` raise `DefinitionError`.
- `HTTPXTransport(client, ...)` refuses options beside a client. They were
  ignored.
- A failing `next_page` raises `PaginationError`.
- `BasicAuth` refuses a username containing a colon.
- `CSVCodec` refuses a row longer than its header.
- `lineage` on a component holds only the classes above it when passed in.
- `MockTransport` refuses a URL without an `http` scheme.
- `endpoint.twin` refuses to write over its source, or to write what has no
  blocking form.
- A cookie given to a transport that makes its own client goes only to the
  client's own origin and to a `HOST` a component declares, whatever the
  cookie's domain. A redirect or link could carry it to another site. A client
  you lend sends its cookies as before.
- Leaving a loop over a stream's chunks early leaves the stream open, so the
  rest can be read. Close it, or use it in a `with` block, to free its
  connection. Leaving `iter_lines` early still closes it.
- A read after a failed read of a stream fails again. It returned nothing, as
  if the body had ended.
- NaN and infinity in a body raise `RequestEncodingError`. They were sent as
  `null`, or as text that is not JSON. Pydantic still sends one in a field
  typed `Any` as `null`. `DictAdapter` and `StdlibAdapter` refuse them in form,
  CSV and spread query values too.
- `StdlibAdapter` builds a mapping's keys as declared, such as `date`,
  `Decimal` or an enum. They stayed text, as those declared `int` or `float`
  still do. A key it cannot build is refused.
- A mapping's keys in a query or form are written as its values are, so a
  `None`, `bytes` or tuple key is refused.
- `StdlibAdapter` refuses a named tuple, builds `Iterable`, `Set` and `deque`
  as declared, and rules out a union member by its `Literal` tag.
- A Pydantic dataclass is sent by alias, and `AdapterRegistry` gives it to
  `PydanticAdapter`.
- `AdapterRegistry` raises `RequestEncodingError` for a body that mixes
  libraries, and `ConfigurationError` for an adapter with no `convert()`. Both
  were `DefinitionError`.
- A type that Pydantic or msgspec cannot build, or an annotation or alias that
  cannot be resolved, raises `DefinitionError`.
- `CSVCodec` writes cells as queries are written, heads the file with the keys
  of every row, and refuses a row shorter than its header, a header that
  repeats a name, a quote that is not closed properly, and a body that is one
  mapping or string.
- `XMLCodec` keeps both values of attributes that differ only by namespace, as
  a list, and refuses `lists="name"`: pass a collection of names.
- A client refuses more when it is made: a host with a bad port, a space or a
  control character, `host=""`, a cache, retry policy or codec that lacks its
  methods, `ADAPTER` set to an instance, an asynchronous observer, `apply` or
  `refresh` on a blocking client, and a default with no text form.
- A component's `HOST` and `ERRORS`, an operation's `errors=` and a mount's
  path are checked when the class is defined.
- `BasicAuth`, `BearerAuth` and `ApiKeyAuth` refuse `None`, `bytes` and masked
  secrets, which were sent as text. A query API key replaces a parameter of its
  name.
- `@mount`, `@operation` and `@operation.get` written without parentheses raise
  `DefinitionError`, as do a bare `Param`, a wire name given to `Body`, a
  second request options parameter, and one whose default is not `None` or a
  `RequestOptions`.
- A placeholder in the query of a declared path is refused, and a complete
  URL's placeholders are checked as a relative path's are.
- A fixed path value given again must be written the same way: `Decimal("1")`
  and `Decimal("1.0")` now differ.
- `RequestOptions` checks `timeout` and `deadline`, and reads iterators in
  `params`, when it is made.
- A `Content-Length` that does not match the body raises
  `RequestValidationError`, in the mocks and over HTTP/1.1. HTTP/2 leaves it to
  the server, whose refusal is a `TransportError`.
- A relative next link is resolved against the page that gave it, not the first
  page.
- An enum used as a parameter name is sent as its value, and a `Flag` as one
  number.
- Relations in `Response.links` are in lower case, and `Response.media_type` is
  `None` for an empty `Content-Type`.
- The mocks refuse a request no real transport could send, refuse to read a
  closed stream, and give a scripted answer before a plain route. A mock made
  from a manifest serves the `content_type` it declares, not a guess from the
  file name.
- A transport class given in place of an instance raises `ConfigurationError`,
  unless its `send` works without one.
- `endpoint.twin` refuses a string, parameter or field it would rename,
  `asyncio` imported under another name, and `aclosing`.
- `status_error` takes no `overrides`. Nothing in Endpoint passed any.
- A component's `HOST` that a client would refuse, such as one with a bad port,
  a space or no host name, raises `ConfigurationError` when the class is
  defined. It failed on each call, or reached another port.
- `FormCodec` writes a top-level key as it writes a nested one, so an enum gives
  its value, and a `None`, `bytes` or tuple key is refused.
- A `GET` or `HEAD` that uploads from a reader that can be read only once is not
  redirected. The second request carried an empty file.
- A redirect to another origin leaves out a `Host` header the caller set.
- `endpoint.twin` refuses a module that calls its own `aiter` or `anext`, which
  became a call of the builtin, and one with `bytes`, `async with ` or
  `async for ` in text it would change.
- A `type` alias that names its class's `T`, such as `Listing[T]`, gives models.
  It gave plain dictionaries. One left with an open `T` raises
  `DefinitionError`.
- A name a decorated function wrote is no longer looked up in its decorator's
  module. One found only there raises `DefinitionError`.
- Under `from __future__ import annotations`, `encoder=name` in a marker uses the
  plain function `name` of the class body the operation was written in, as
  Python does without that line. It used the module's or a builtin. A larger
  expression, such as `partial(name)`, still reads the module.
- A `TypeError` met while `MsgspecAdapter` reads a value, such as one from a
  `default_factory`, raises `ResponseValidationError`, as the other adapters
  do. It raised `DefinitionError`, which now means the type cannot be built.
- `type_argument` raises `DefinitionError` for a `*Ts` that nothing filled, or
  that was given an unpacked tuple. It returned the parameter or the tuple.
- `type_argument` returns `NoneType` for a parameter whose default is `None`, as
  it did for a subclass or an explicit `None`. It returned `None`.
- `@operation` and `@mount` raise `DefinitionError` for a `partial`, a
  `partialmethod` or a callable object, and `@operation` for a `classmethod`.
  A class holding one fails when it is defined, not at the call.
- A mount that fixes a value over a different one raises `DefinitionError` also
  where a value has no path text. It raised `RequestValidationError`.
- `StdlibAdapter` reads a `Flag` from its number, and an enum of lists, tuples
  or dictionaries as an enum. A list in place of a flag is refused, and in a
  union such as `Perm | int` the flag is tried first.
- `StdlibAdapter` builds `Counter`, `OrderedDict` and `defaultdict` as declared,
  with their keys built. They were plain dictionaries with text keys. As with
  `dict`, a key that is not text, such as the date of a `Counter[date]`, cannot
  be sent back. A missing key of a `defaultdict` makes an empty builtin value,
  and is a `KeyError` where the value type is any other.
- `MockTransport` and `AsyncMockTransport` refuse what the real transports do: a
  `Content-Length` that does not match a body with files, `Host` or
  `Transfer-Encoding` named twice, and a `Transfer-Encoding` that is not
  `chunked`. They accepted these, so a test could pass where the call fails.
- A client takes the same `timeout` and `deadline` values as a call, such as a
  `Fraction` or `Decimal`. A limit too large for a `float` means no limit.
- A value filled into the port of a complete URL raises `RequestValidationError`
  if it holds an `@`. It sent the request to the host named after the `@`.
- `endpoint.twin` refuses a module that binds `next` or `iter` itself, a field
  included, and calls the builtin `anext` or `aiter`. The blocking copy could
  call the module's own.
- `endpoint.twin` refuses a `typing.Awaitable[...]` nested too deeply for it to
  open. It left the name in the copy.
- `endpoint.twin` refuses `aiter` or `anext` used as a value, such as
  `f = anext` or `(anext)(x)`, even where the name is your own, and
  `builtins.anext` by any name the module gives `builtins`. The copy kept the
  awaited builtin, and failed when it ran.
- A Pydantic dataclass inside a standard dataclass is read and sent by Pydantic
  under `StdlibAdapter` and `AdapterRegistry` too. Its values are checked, its
  own settings for unknown keys apply, and its computed fields are sent. A
  standard dataclass in an untyped field of one is sent by its Python names,
  with `null` for `None`, and a subclass in a typed field sends only the fields
  of the declared type.
- A cached body is stored as it is, not as Base64, so an entry is smaller and
  read sooner. Entries cached before are still read, but an older Endpoint
  sharing the store fetches the new ones again, and a store has to keep bytes
  that are not text.
- A complete answer whose body does not match its `Content-Encoding` raises
  `ResponseDecodingError` and is not sent for again. It was a `TransportError`,
  which a retry policy repeats. `AttemptEvent.error` may hold either.
- `HTTPXTransport(timeout=...)` and its awaited twin read a number as a client
  does: infinity is no limit, and zero, a negative number and NaN raise
  `ConfigurationError`. Calls failed with Python's own errors.
- A page limit below 1 is refused: `page_limit=` with `DefinitionError` where it
  is declared, and `paginate` and `paginate_async` with `ConfigurationError`.
  One page was fetched and yielded first.
- A value that ends a host name written in a URL, as in `https://api.{tld}/x`,
  may not hold `@`. It could send the request to another host.
- `type_argument` raises `DefinitionError` where the type found still has an open
  `*Ts` in it. It returned the unfilled type.
- `@mount` on an operation, another mount or a property raises `DefinitionError`
  where it is declared.
- A header with an empty name raises `RequestValidationError` when the request is
  built. Over HTTP/2 it raised a raw `IndexError`.
- `twin` refuses more modules it would convert wrongly, such as one where two
  names of a scope become the same name.

### Added

- `on_attempt=` on a client, called with an `AttemptEvent` for each request
  sent, timeouts and lost connections included. Its `CallContext` names the
  operation, path template, call and attempt.
- `before_send=` on a client, which may wait before each request, or refuse it.
  An `AsyncClient` awaits it, and the wait counts towards the deadline.
- `needs_refresh` on credentials, typed by `ExpiringAuth`, renews them before the
  API refuses them.
- An open file or an iterator of `bytes` as a request body, read as it is sent.
- `Request.expires`, when the deadline of its call passes.
- `iter_lines()` on `Stream` and `AsyncStream`.
- `RenewableAuth`: credentials with a `refresh` method are renewed after a 401,
  once for all the calls refused together, and the request is sent again.
- `RequestOptions(params=)`, and a `None` header or parameter there, or a `None`
  header in `request`, which leaves out a default. A `timeout` of `math.inf`
  sets no limit.
- `host=` on a mock `Route`, `limit=`, `remaining=` and `reset=` on
  `RateLimit.read` and `RateLimitTracker`, and a positional path on `@mount`,
  which frees the name `path` for a placeholder.
- `request` and `follow` accept a union such as `Item | None` under a type
  checker, giving `Any`.

- `Response.cacheable`, which a transport sets False to keep a response out of
  the cache.
- `@operation.get("/path")`, and `post`, `put`, `patch` and `delete`. Each is
  `@operation` with its method filled in.
- `formats=` on an operation, and `.using(...)`: one declaration answers in
  several representations, each a `Format` with its own model.
- `type_argument`, which says what fills a generic class for one value. A link
  declared `Reference[Species]` can then be followed without naming a model.
- A mount may return `Listing[ActionsPage]`. It had to name a subclass before.
- An operation on a generic component resolves `T` to the model its subclass
  names, so one `Records[T]` base serves every kind of record. It returned a
  dictionary before. A `T` nothing fills now raises `DefinitionError`.
- `ERROR_BASE` on a client: one error every status failure also belongs to.
- `RetryPolicy(reset_after=RateLimitReset())` waits for a spent allowance to
  reset. Without it a policy waits as before.
- `.items(...)` beside `.pages(...)`, which yields what a listing's pages hold.
- `list_operations` and `uncalled_operations` in `endpoint.testing`: every
  operation a client declares, and those nothing called.
- `check_operations` in `endpoint.testing`, which finds a broken declaration
  without calling it.
- `Response.error_body`: an error rule can choose by a code in an XML body, or
  in any other the client's codecs read.
- `unwrap=` on an operation returns what is inside the envelope `response=`
  names.
- Retries, retry budgets, deadlines, idempotency keys and redirects.
- `request()` on clients and components, for undeclared calls.
- `StdlibAdapter`, `AdapterRegistry`, and codecs for XML, CSV and forms.
- `Stream`, `AsyncStream` and `Result`.
- `paginate`, `paginate_async`, `RateLimit` and `RateLimitTracker`.
- `RequestOptions`, `Query(spread=)`, parameter `encoder=`, component
  `HOST`, and error rules that read the response.
- `ClientOptions`, which types the settings a wrapper's constructor passes on.
- `next_page=` and `page_limit=` on an operation. `api.items.list.pages(...)`
  then yields every page, with the operation's own arguments, errors and types.
- `PagedCall` and `AsyncPagedCall`, which type an operation read from an
  instance.
- `headers=` on an operation, for headers it always sends.
- `error_message` on a client, and `HTTPStatusError.detail`, for the
  explanation an API puts in an error body.
- `python -m endpoint.twin`, which generates a blocking tree.
- `MockTransport.script` for sequences and failures; `py.typed`.
- `Request.is_foreign`, which says that a request leaves the origin its call
  was addressed to. A transport that adds credentials of its own should hold
  them back there.

### Fixed

- An idempotency key the caller sends as a header is kept. A generated one
  replaced it.
- A marker inside a union or a `type` alias is read.
- A dataclass or `TypedDict` extending a generic one keeps its item model.
- An operation named `list` no longer breaks `list[...]` in its class on Python
  3.14.
- A cache store that raises no longer loses the response, and the body of a
  `GET` is part of its cache key.
- Status errors can be copied and pickled.
- `bind` works for a component with its own `__init__`.
- `bytes | None`, `str | None` and `Response | None` are understood.
- A timeout shorter than the deadline raises `EndpointTimeoutError`.
- `status=302` is honoured with `MAX_REDIRECTS` set.
- `AdapterRegistry` reads a recursive `type` alias. `StdlibAdapter` resolves a
  class's annotations once, reads text for `int | None` as for `int`, picks the
  union member that fits best, and reports a `TypeError` from `__post_init__` as
  `ResponseValidationError`.
- A walk stops at a link back to its first page, and `paginate` at an empty
  token.
- A query API key is not added to a URL that already carries it.
- Text is written in the charset its media type names, and read without a byte
  order mark. `csv.Error` becomes `ResponseDecodingError`.
- A closed `httpx2` client that was lent raises `ConfigurationError`.
- An unexpected 2xx says which status was expected, and an argument error names
  its operation.
- A path value of `..` was resolved by HTTPX, so `remove("..")` was sent to
  another path. It is refused now, as above.
- A `reset_after` function returning a negative number means no wait. The
  blocking client raised `ValueError`.
- An error about a header that cannot be sent no longer shows the header's
  value, which may be a token with a stray line break.
- A stream is closed when a hook, an error rule or a retry policy raises. Its
  connection was never released.
- `SQLiteCache` can be shared by threads, as `MemoryCache` can. It failed, or
  read another thread's row.
- A damaged cache entry costs a request. Its body could be read as empty.
- A redirect to a malformed URL is not followed, and a malformed `Link` is left
  out. `follow` refuses one with `RequestValidationError`. Each raised
  `ValueError`.
- More failures raise an `EndpointError`: a body nested too deeply, a value a
  dataclass's `__post_init__` refuses, an unhashable item of a set, reading a
  closed stream, CSV rows that are not mappings, a header outside ASCII, and
  text UTF-8 cannot hold.
- `RetryPolicy` no longer overflows after 1,024 attempts.
- The sdist no longer holds tests without the files they need.
- `HTTPXTransport` and `AsyncHTTPXTransport` accept a response HTTPX never
  timed, as its own `MockTransport` may give. They raised `RuntimeError`.
- `StdlibAdapter` and `AdapterRegistry` keep the arguments of a generic `type`
  alias, such as ``Several[Post]``. The items were left as dictionaries.
- One annotation that cannot be resolved no longer makes a valid parameter
  marker beside it raise.
- `httpx`'s request log no longer shows the query, or a username and password,
  of a URL Endpoint sends. A query API key was logged at `INFO`.
- A username and password in a client's host no longer reach Endpoint's log,
  its error text, or the `repr` of a client, request or response.
- Cache entries are kept apart by credential. Two users sharing a store
  could receive each other's data.
- Cache keys no longer confuse a parameter containing `&` with two.
- Response headers are found in any case.
- `media_type=` and `Body(media_type=)` accept parameters, such as
  `application/json; version=1`.
- A malformed Pydantic `Json` field raises `ResponseValidationError`.
- A client in a `with` block keeps its own type.
- `async def` declarations type as one coroutine, not two.
- Query values holding a percent sequence arrive intact.
- `XMLCodec` keeps text that follows a child element, and an attribute or
  child called `text`. A name in `lists` that is also an attribute no longer
  raises `AttributeError`.
- `Retry-After` is read when it is a date, and not only a number of seconds.
- `HTTPStatusError.body` is decoded through the client's codecs where it is not
  JSON. It was `None` for an XML error.
- Two clients no longer share cached plans, and with them error maps.
- Headers differing only by case are no longer sent twice, whether they come
  from a client's `HEADERS`, its `headers=` or one mapping holding both.
- A cached body no longer answers for another URL or credential after a
  redirect or a renewal, and a 304 keeps the stored body's `Content-Type`,
  `Content-Length` and `Content-Encoding`. Entries cached before are fetched
  again once.
- Passwords and queries are hidden in more errors: a malformed URL's, a path's,
  one about an unknown placeholder, and a refused URL's. The `repr` of
  `BasicAuth` hides its username.
- A body's own type wins over a client's `Content-Type`, so an upload keeps its
  boundary.
- A `bytearray` or `memoryview` inside a multipart file tuple is sent. It
  raised `AttributeError`.
- A call keeps its query where the `httpx2` client has parameters of its own.
- A header or parameter given as a generator is sent on every page and retry.
  Later ones were empty.
- Client default query parameters and `RequestOptions(params=)` are written as
  any query value is.
- A `None` for `Query(spread=)` sends nothing, and spread `bytes` that are not
  JSON raise `RequestValidationError`.
- A mount follows a `type` alias to its component.
- Generic classes are filled in more cases: a base argument written as text, a
  variadic parameter, a parameter's default, and a subclass of a generic
  Pydantic model.
- An annotation naming a class in the component's body, an enclosing name not
  yet assigned, or the operation's own type parameter is resolved.
- Bodies that are nested too deeply, hold a lone surrogate, or start with a
  byte order mark no longer raise another library's error.
- An ordinary exception from a dataclass's `__post_init__` is a
  `ResponseValidationError`.
- An unknown charset, or a body its charset cannot read, raises
  `ResponseDecodingError`, from `iter_lines` too. XML in a charset Expat does
  not know is read.
- `FormCodec` takes any mapping, and refuses text that is not UTF-8.
- A `Link` header holding quoted commas or semicolons is read whole.
- A fractional rate-limit reset is waited for in full, and ten successes earn
  one retry.
- A deadline that cuts off the body of a refused stream raises
  `DeadlineExceededError`.
- A redirect whose port is not a number is not followed.
- A rejected response can be copied and pickled.
- `SQLiteCache.close` waits for a call in progress, and a failed commit is
  rolled back.
- `Result` is covariant, and `.items(...)` is typed for a listing or page that
  may be `None`.
- The signature of an operation read from an instance no longer shows `self`.
- `endpoint.twin` rewrites the awaited names of the standard library, such as
  `asynccontextmanager` and `anext`, and reads a source with a byte order mark.
- The `GET` after a 303 no longer carries headers that describe the dropped body,
  such as `Content-Length`, which made it fail.
- A redirect to an address HTTPX cannot read raises `TransportError`. It raised
  `ValueError`.
- A time limit longer than a Windows socket can hold, about 24 days, is no
  limit. It raised `OverflowError`.
- `endpoint.twin` refuses an import of an `asyncio` submodule, and `aclosing`
  reached through an alias. It wrote a copy that could not work.
- `HTTPXTransport` and `AsyncHTTPXTransport` accept a `Decimal` or `Fraction`
  `timeout`, as a single call does.
- On Python 3.14, an operation named `list` no longer makes a class or alias in
  the component's body read as the module's, or be refused.
- `PydanticAdapter` and `MsgspecAdapter` raise `DefinitionError` for a type that
  cannot be built. Some let a raw Python error out, or blamed the response.
- `PydanticAdapter` raises `RequestEncodingError` where a model's own code fails
  while it is sent, or the model could not be built. It let the error out.
- `MsgspecAdapter` sends a `str` subclass as its text. It refused one.
- On old versions of msgspec, a set item that cannot be hashed raises
  `ResponseValidationError`. It raised `DefinitionError`.
- A collection in `RequestOptions.params` that can be read only once is sent.
  It was dropped with no error.
- A CSV body with a blank line before its rows says that its header is blank.
- `class Two[A, B = A]` may be named `Two[int]`, both in a mount and for
  `type_argument`. The default was said to be left open.
- `StdlibAdapter` refuses items for a field declared `tuple[()]`.
- `StdlibAdapter.convert` raises `ResponseValidationError` for a number too long
  to write, a signalling NaN, and any other ordinary error a value causes.
- `PydanticAdapter.convert` raises `ResponseValidationError` for a list nested
  too deeply for an enum. It let the `RecursionError` out.
- A response that HTTP/2 does not allow raises `TransportError`, and is retried
  where the policy allows. It was blamed on the request, or let `h2`'s own
  error out.
- A `Transfer-Encoding` that is not `chunked` raises `RequestValidationError` at
  once. It was retried as a `TransportError`.
- A time limit that is wrong and cannot be written out raises Endpoint's error.
  It raised Python's.
- A redirect to an IP address that cannot exist is not followed, and raises
  `HTTPStatusError`. It raised `RequestValidationError`.
- A Pydantic dataclass inside a standard dataclass keeps its aliased values,
  both read and sent. They were lost with no error.
- A blocking `Client` that refuses an awaited `refresh` or `before_send` makes no
  transport first. It left one open.
- `type_argument` keeps the metadata of a target written as text, such as
  `Link["Annotated[User, ...]"]`. It was lost.
- `from_manifest` is typed as the mock transport it returns.
- `ERRORS = {404: None}` on a client restores Endpoint's own class, as it did on
  a component or an operation. It was refused.
- Type checkers accept `None` in `ERRORS` and `CODECS`, and an `httpx2.Timeout`
  or a tuple as a transport's `timeout`.
- A `Host` header in the options of a transport Endpoint made stays with the
  client's own server. A redirect took it to another.
- An HTTP/2 answer whose status is not a number raises `TransportError`. It
  raised a raw `ValueError`.
- A CSV value in a column with no name is no longer dropped where the header has
  several such columns. It raises `ResponseDecodingError`.
- A request with a query value of `bytes` works on a client with a cache. It
  raised `TypeError`.
- A query argument that is a collection which reads only once is sent with every
  page of a walk. Later pages left it out.
- `type_argument` resolves a model named as text at any depth, such as
  `Link[list["Card"]]`.
- A member named as the argument of a Pydantic model, as `date` in `Page[date]`,
  no longer hides the type on Python 3.14.
- The `repr` of a client whose setup failed no longer raises.
- A `RuntimeError` that Pydantic raises for a body or a response is reported as
  Endpoint's own error. A model's `NotImplementedError` still passes through.
- `StdlibAdapter` fits any value to `Any` where a union names it among its
  members, and refuses items for a `*Ts` model named with no types.
