# 010: Show an API's own error message

- **Priority:** high
- **Status:** proposed 2026-12-21
- **Extends:** backlog item B-07 and completed proposal 007

## Problem

Almost every API explains a failure in the body, at one fixed place. Endpoint
raises `GET ... returned 400` (`src/endpoint/errors/rules.py:63`) and offers no
way to say where the explanation is. Each example adds classes to read it, and
covers only some statuses:

| Example | Explanation at | Shown for | Not shown for |
|---|---|---|---|
| Congress | `error.message` | none; needs `.detail` | all |
| FRED | `error_message` | 400 | 429, 500 and others |
| GitHub | `message` | none | all |
| Minecraft | `error.message` | none | all |
| NWS | `detail` | 404 | 400 and others |
| Open-Meteo | `reason` | 400 | others |
| Scrydex | `error.message` | none; reads the wrong key | all |
| Stripe | `error.message` | 400, 402, 409 | 401, 403, 404, 429, 5xx |

Live, NWS answered 400 with every accepted value for a bad parameter. The
exception showed none of it.

Second, `HTTPStatusError.body` reads JSON only (`src/endpoint/errors/status.py:44`)
and ignores the client's codecs. FRED therefore builds a second `XMLCodec` inside
its error class (`examples/fred/errors.py:22`), and handles `text/xml` but not
`application/xml`.

## Examples affected

[Congress](../../congress.md), [FRED](../../fred.md), [GitHub](../../github.md),
[Minecraft](../../minecraft.md), [NWS](../../nws.md),
[Open-Meteo](../../open_meteo.md), [Scrydex](../../scrydex.md) and
[Stripe](../../stripe.md).

## Proposed change

1. **Decode the body as the client would.** `response_error` gives the exception
   the client's codecs, and `body` uses them. It stays lazy, and `None` when the
   body does not decode.
2. **Let a client say where the message is.** One function covers every status:

   ```python
   class Stripe(Client):
       @staticmethod
       def error_message(body: Any) -> str | None:
           return body["error"]["message"]
   ```

   The base method returns `None`. The result is available as
   `HTTPStatusError.detail` and is added to the text:
   `GET /v1/customers/x returned 404: No such customer: 'x'`.

A body of another shape must not hide the failure, so `KeyError`, `TypeError`,
`IndexError` and `AttributeError` from the function count as `None`.

Endpoint still imposes no error schema. It asks where the message is, and never
guesses. `ERRORS` keeps its job of choosing the class.

## Alternatives

- **Leave it to each example.** All eight have a gap today.
- **Look for common keys (`message`, `detail`, `error`).** Guesses about an API, and
  is wrong without warning.
- **A default class in `ERRORS`, such as `ERRORS = {"*": StripeError}`.** Replaces
  the framework's class, so `except NotFoundError` stops working.
- **A dotted path, `ERROR_MESSAGE = "error.message"`.** Shorter, but cannot join
  NWS's `parameterErrors`. A function can.
- **Only the codec half (B-07).** Fixes FRED's XML and none of the missing messages.

## Compatibility

- Clients that do not define `error_message` keep the same text and classes.
- `body` may return a mapping where it returned `None`, for a non-JSON error with a
  registered codec. FRED's override can then be deleted.
- An existing subclass that already defines `detail`, as NWS's does, still wins.
- Messages can contain user data, so the guide should say that they reach logs.
  Endpoint's own logger should not include them.

## Review

**Overall:** proceed with changes. Both halves are worth doing and work for any
API. As written, the design breaks the layer rule. If `detail` is stored in the
obvious way, it also crashes existing exception classes.

Paths are relative to `endpoint/`. The improved design was prototyped in a copy of
the package. The suite (without `test_docs.py`) and strict `mypy` passed.

### Recommendations

#### Decode the body as the client would

- **Verdict:** improve
- **Reason:** `HTTPStatusError.body` does read JSON only
  (`src/endpoint/errors/status.py:46`). Two problems with the change as described:
  - `response_error` is in `errors`, the lowest layer, and cannot import
    `find_codec`. It also has no access to the client's codecs.
  - Trying the codec first loses bodies that decode today. JSON labelled `text/xml`
    or `text/csv` currently works, and would become `None` or nonsense rows.
- **Change:** leave `response_error` alone. Add `engine/failures.py` with
  `status_failure(runtime, response, rules)`, which calls `response_error` and then
  gives the exception a decoder. Call it from `decode_result`
  (`src/endpoint/engine/responses.py:58`) and `process_response`
  (`src/endpoint/operations/results.py:54`). The decoder tries JSON first, then the
  codec for the media type, then returns `None`. Everything that decodes today
  gives the same value. Set the decoder as a private attribute after construction,
  so subclasses that define `__init__(message, response)` keep working.

#### Let a client define `error_message`

- **Verdict:** accept
- **Reason:** a method fits the existing hooks (`error_map`, `default_adapter`), and
  a function can handle shapes a path cannot. Scrydex shows why: its API sends
  `error` as a string or as an object (`../scrydex/docs/http.md:103-112`).
- **Change:** carry it on `Runtime` as a new field, so components and followed URLs
  use it too. The hook must return a non-empty `str`; treat anything else as `None`.

#### Expose `detail` and add it to the text

- **Verdict:** improve
- **Reason:** if `HTTPStatusError.__init__` assigns `self.detail`, any subclass with
  a `detail` property fails while the error is being built. I reproduced it:
  `AttributeError: property 'detail' ... has no setter`. NWS, Congress and Scrydex
  all have that property, so their users would get an `AttributeError` in place of
  the API's error.
- **Change:** make `detail` a read-only property on the base class. Build the text
  in `HTTPStatusError.__str__` from the hook's result, not from `self.detail`. This
  keeps decoding lazy and lets a subclass override `detail` safely.

#### Count four exceptions from the hook as `None`

- **Verdict:** improve
- **Reason:** the principle is right, but four types are not enough. A hook that
  parses text can raise `ValueError`, which would replace the HTTP failure with an
  unrelated error.
- **Change:** catch `Exception`, treat it as `None`, and log the exception's type at
  DEBUG so an author can find a broken hook. Skip the hook when the body is `None`.

#### Keep messages out of Endpoint's own log

- **Verdict:** accept
- **Reason:** already true. The log calls in `engine/hops.py` and
  `engine/attempts.py` record the request, status and exception type only.
- **Change:** state it in the guide, with the warning that the text may hold user
  data.

### Required cascading changes

- `src/endpoint/engine/runtime.py`, `src/endpoint/clients/base.py`,
  `src/endpoint/engine/__init__.py`: the new field, the hook and the export.
- The examples need edits, or they keep hiding the new text:
  - `examples/scrydex/client.py:77`: remove `ScrydexError.detail`. It reads the wrong
    key and would override the correct value. `tests/test_scrydex.py:257` uses the
    same wrong shape, so correct its body.
  - `examples/fred/errors.py`, `examples/nws/errors.py`,
    `examples/open_meteo/errors.py`, `examples/stripe/errors.py`: remove the
    `__str__` overrides, which replace the whole text. Remove FRED's `body` too.
  - `examples/congress/errors.py`: remove `detail`, now inherited.
  - All eight clients in the table define `error_message`. FRED's must read
    `error_message` from JSON and `message` from XML. Regenerate
    `examples/github/client.py` from `aio.py`.
- `tests/`: add a mislabelled JSON body, an XML body, a hook that raises, a hook that
  returns a non-string, and a subclass with its own `detail`.
- `docs/guides/errors.md`, `docs/guides/clients.md`, `CHANGELOG.md`: document the
  hook and the longer text.
- `development/backlog.md`: close B-07.

### Out of scope

- Catch-all SDK exceptions, such as `except StripeError` for every status. That is
  about the class, not the message, and is recorded per example.
- Giving `ERRORS` functions the decoded body. They receive a `Response` and can read
  JSON only, so an XML API cannot choose a class by its error code. This is a real
  gap that needs its own proposal.
- Explanations sent in a header. No example needs it.

### Conflicts and dependencies

- **015** changes how XML text decodes, so it can change an XML error body. Do 015
  first.
- **014** edits `operations/results.py` too, in a different part.
- **008** benefits: followed pages get the same text.

### Open questions

- None.
