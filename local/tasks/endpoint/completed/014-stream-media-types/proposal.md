# 014: Check the media type of a stream

- **Priority:** medium
- **Status:** proposed 2026-12-21
- **Extends:** completed proposal 006, which made `media_type=` strict

## Problem

`docs/operations.md:25` and the `operation` docstring say that a body labelled as
another type raises `ResponseDecodingError`. For a stream it does not. `process_response` returns any
reply that is not a `Response` before the check
(`src/endpoint/operations/results.py:51`).

Given a `text/html` reply with status 200, FRED's two CSV operations disagree:
`graph.rows` raised, and `graph.download` returned the HTML as data. Streams are used
for files written straight to disk, where a wrong body is hardest to notice.

Enforcing it as it stands would break GitHub. There, `application/octet-stream` means
"send the file itself", and the reply may be labelled with the file's real type.
`media_type=` both asks and requires, and this operation needs only to ask.

## Examples affected

- [FRED](../../fred.md): `download` accepts an error page as CSV.
- [Minecraft](../../minecraft.md): `export` declares `application/zip`, unchecked.
- [GitHub](../../github.md): `download` asks for a type it must not require.

## Proposed change

1. Check the media type of a `Stream` and `AsyncStream` from its headers before
   returning it. Close the stream before raising, so its connection is released.
2. Add `accept=` to `operation` and `async_operation`. It sends `Accept` and checks
   nothing. Giving both `accept=` and `media_type=` raises `DefinitionError`.
3. Change GitHub's `download` to `accept=` in the same commit.

An unlabelled or `application/octet-stream` body still passes, as now. Asking and
requiring are both plain HTTP, so nothing here is specific to an API.

## Alternatives

- **Leave it to each example.** Each would compare headers by hand and must remember to
  close the stream.
- **Document that streams are unchecked.** Leaves the riskiest case unprotected, and the
  two forms of one download still disagree.
- **Enforce it without `accept=`.** Breaks GitHub downloads. A `Header` parameter could
  stand in, but then every caller would pass a constant.

## Compatibility

A streaming operation that declares `media_type=` and receives another type now raises.
Authors who only meant to ask switch to `accept=`. This belongs in the changelog as a
behaviour change.

## Review

**Overall:** proceed with changes. The gap is real and streams should be checked.
Reusing the current check would do nothing, closing needs a place that can await, and
a more general option should replace `accept=`.

Paths are relative to `endpoint/`. The improved design was prototyped in a copy of the
package. The suite (without `test_docs.py`) and strict `mypy` passed, and the stream
was closed in both modes.

### Recommendations

#### Check a stream's media type before returning it

- **Verdict:** improve
- **Reason:** `process_response` does return a stream unchecked
  (`src/endpoint/operations/results.py:51`), and a `text/html` reply to an operation
  declaring `application/zip` came back as data. But `check_media_type` returns early
  when `response.is_empty`, and a stream's `response` always has empty content. Calling
  it on a stream would pass every reply, and the check would look finished while doing
  nothing.
- **Change:** move the `is_empty` test out of `check_media_type` into the branch for
  whole responses. In the stream branch, call
  `check_media_type(plan.media_type, reply.response)`.

#### Close the stream before raising

- **Verdict:** improve
- **Reason:** `process_response` is shared by both modes and never awaits
  (`docs/execution.md`), but `AsyncStream.close` must be awaited. The proposal does not
  say where closing happens.
- **Change:** close in the two callers, `operations/blocking.py:55` and
  `operations/awaited.py:56`. On `ResponseDecodingError`, close the reply if it is a
  stream (`await` it in the awaited one) and re-raise.

#### Add `accept=`

- **Verdict:** replace
- **Reason:** separating "ask for" from "require" is right. But `accept=` handles one
  header, and the need is wider: an operation cannot declare any fixed header today.
  APIs commonly want one on particular operations, such as `Prefer`, or a beta or
  version header. Each would need another option, or a `Header` parameter that every
  caller sees.
- **Change:** add `headers: Mapping[str, str] = {}` to `operation` and
  `async_operation`. In `plan_call`, merge them over the `Accept` from `media_type=`
  and under the call's own arguments. The amount of code is about the same, and no rule
  against combining is needed: `media_type=` sets what to require, and a declared
  `Accept` changes only what is asked. Some APIs need both, asking for a vendor type
  and answering `application/json`.

#### Change GitHub's `download` in the same commit

- **Verdict:** accept
- **Reason:** `examples/github/aio.py:106` would otherwise fail on a file labelled with
  its real type.
- **Change:** use `headers={"Accept": "application/octet-stream"}`.

### Required cascading changes

- `src/endpoint/operations/`: `decorators.py`, `base.py`, `plan.py` and `arguments.py`
  carry the new option.
- `examples/github/client.py`: regenerate it from `aio.py`.
- `tests/`: in both modes, test a wrong type (raised and closed), a correct type, an
  unlabelled body and `application/octet-stream`. Test GitHub with a ZIP label, and
  FRED's `download` and Minecraft's `export` with an HTML reply.
- `docs/operations.md`: add `headers` to the table.
- `docs/architecture.md`: add the operation's headers to the precedence row, between
  the argument and the client.
- `docs/guides/models.md`: explain asking without requiring.
- `CHANGELOG.md`: list the stream check as a change that may break existing code.

### Out of scope

- Component-level headers. No example needs them yet.
- Media type checks for `follow` and `request`. They declare no type.
- Lists or wildcards in `media_type=`. A separate idea with no example behind it.

### Conflicts and dependencies

- Do it before **008**, which edits the same decorators, plan and `__get__` methods.
- **013** should come first, so a declared `Accept` replaces the client's in any case.
- **010** edits `operations/results.py` too, in a different part.

### Open questions

- None. Decided by the owner on 2026-12-21: add `headers=`, not `accept=`.
