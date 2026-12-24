# Module: messages.headers

- Stage: verified
- File: endpoint/src/endpoint/messages/headers.py

## Considered

- `Headers` compares case-sensitively with a plain dict: `Response(200, {"Content-Type": "a"}).headers == {"Content-Type": "a"}` is `False`. This is the normal `Mapping.__eq__`, and the docstring says iteration yields lowercase names. No caller in `src` or `examples` compares a `Headers` with a dict that has capitals. It would matter if `Headers` were reused for recorded calls (see messages.headers-E1 (now testing.router-02)).
- `None in headers` and `headers.get(None)` raise `AttributeError`. The key is typed `str`, and no caller passes anything else.
- A `KeyError` names the lowercased key. Cosmetic.
- `Headers` holds one value per name, so repeated `Set-Cookie` headers arrive joined. The transports join them before this class sees them, and `Response.raw` keeps the original.
- `Headers` has `__slots__` and no `__reduce__`. `copy`, `deepcopy` and `pickle` of a `Response` work on 3.12 and 3.14.
- The transports and `MockRouter.resolve` lowercase names before building a `Response`, which `Headers` does again. Harmless repetition.
- `strip_credentials`, `headers_without` and the redirect code each filter headers by lowercased name instead of calling `merge_headers` with `None` values. Each is three clear lines. `merge_headers` would also drop case duplicates, which those do not ask for.
- `merge_headers` runs several times per request. One merge of five headers with one took 1.9 µs on 3.14, which is nothing next to a network call.
- A mapping class and a function share this module. Both are the one job of treating header names without regard to case.
- Removing a header with `None` (I-045) works through `RequestOptions` and `headers=`, and is covered by tests (M11, M14).
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/messages.headers.md`.

## Minor

- none

## Unproven

- none
