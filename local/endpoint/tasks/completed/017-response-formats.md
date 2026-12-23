# 017: Response Formats Proposals

- **Priority:** low
- **Status:** implemented 2026-12-21. See "Result" under Remarks.
- **Source:** backlog entry B-06; written as proposal 009.

## Overview

Some APIs answer one address in several shapes, depending on the `Accept`
header. Endpoint ties an operation to one model, so an SDK declares the same
path and arguments again for each shape.

This proposal (B-06) lets one operation list its other formats, each with its
own model. The caller picks one: `api.alerts.active.using(FEED)(area="LA")`.
The arguments are declared once, and a type checker knows which model comes
back. The saving is modest, so this belongs after U-07 and B-03.

### Alignment
**Goal:** Declare an operation once, however many shapes it can answer in.
**Done when:** The NWS example declares `active` and `retrieve` once each, with `feed` and `linked` as formats of them; both type checkers infer each model; an undeclared format raises.
**Assumptions:** The format is chosen by the `Accept` header. A second real API was the condition for building this.

## §1 - Current State Summary

NWS declares two pairs of operations that differ only in media type and model:
`retrieve` and `linked` on points (`endpoint/examples/nws/client.py:70-90`),
and `active` and `feed` on alerts
(`endpoint/examples/nws/client.py:107-117`). Each pair repeats its path and
arguments, and a new filter must be added to both.

### A second API needs it

| API | What its documentation says |
|---|---|
| [GitHub, repository contents](https://docs.github.com/en/rest/repos/contents) | A directory is a list by default. With `application/vnd.github.object+json` it is an object with an `entries` list |
| [GitHub, starring](https://docs.github.com/en/rest/activity/starring) | `application/vnd.github.star+json` adds when each star was made, wrapping the user or repository in a new object |
| [npm registry](https://github.com/npm/registry/blob/main/docs/responses/package-metadata.md) | `application/vnd.npm.install-v1+json` returns a shorter document |

GitHub's contents and npm were confirmed live on 2026-12-21. The npm document
for one package went from twelve fields to four, one of which the full
document lacks. The stargazer list needs a token and was not called.

### `media_type=` does not fit GitHub

Endpoint sends `media_type=` as `Accept`, then rejects a body labelled as
anything else (`endpoint/src/endpoint/operations/results.py:63`). GitHub answers
`object+json` with the label `application/json`, so that check fails. The
error was reproduced with a stub answer carrying GitHub's label. An SDK can
set `headers=` for what to ask and `media_type=` for what to require, so this is
awkward rather than blocked.

The check itself is sound. It is a settled decision, and it stays.

## §2 - Principle Evaluations

| Criterion | Now | Proposed | Why |
|---|---|---|---|
| Arguments are declared once | violates | meets | One signature serves every format |
| A type checker knows each result | meets | meets | Separate operations are exact today; the prototype was too |
| A wrong format is caught | meets | partially meets | An undeclared format is caught when called, not by a type checker |
| Easy to find | meets | partially meets | `alerts.feed` shows in an editor; a format must be known by name |
| The label check works for GitHub | partially meets | meets | It takes two settings today. A format holds both |

## §3 - Proposed Upgrade

**Shape.** A small public class pairs a media type with a model, `formats=`
lists what an operation supports, and `.using(...)` picks one:

```python
FEED = Format(ATOM, AlertFeed)

class Alerts(Namespace[AlertCollection]):
    @operation(OpMethod.GET, "/", media_type=GEO_JSON, formats=(FEED,))
    def active(self, area: Areas = None) -> AlertCollection: ...

api.alerts.active(area="LA")              # AlertCollection
api.alerts.active.using(FEED)(area="LA")  # AlertFeed
```

`label=` covers an API that labels its answer as something else:

```python
TREE = Format(OBJECT_JSON, Directory, label="application/json")
```

**Behaviour.** `.using()` returns a call with the same arguments and the
format's model. A format the operation does not list raises `DefinitionError`.
Without `formats=`, nothing changes. Errors, retries, authentication and
caching follow the operation. `unwrap=` and `next_page=` read the default model,
so they do not carry over.

Each format is kept as its own copy of the operation, made once. Request plans
are stored per operation (`endpoint/src/endpoint/operations/base.py:176`), so a
new copy for every call would grow that store without limit.
`uncalled_operations` reports a declared format no test calls.

**Data.** Nothing to convert.

**Cost.** Another way to call an operation, on both the blocking and the async
call types.

### Rejected alternatives

| Alternative | Why it lost |
|---|---|
| Leave it as it is | It works. It loses only on repeated arguments, which is why this ranks last |
| Overloads on an `accept` argument | Tested in both checkers: the call is typed, but `.pages()` and `.items()` are no longer visible. Each format still repeats the signature |
| A table from media type to model | The result has no type a checker can read |

### Excluded on purpose

- **Formats chosen by a query parameter**, such as FRED's. Its JSON and XML
  share one set of models, and its CSV takes different arguments.
- **NWS's `export`**, which returns any format undecoded.
- **Walking pages in another format.** No API found needs it.

## §4 - Upgrade Roadmap

| Field | Phase 1: formats | Phase 2: the example |
|---|---|---|
| **Goal** | One operation can answer in several models | NWS stops repeating itself |
| **Touches** | `operations/`, `testing/inventory.py`, the package exports, the models guide | `examples/nws/`, `tests/test_weather_and_fred.py` |
| **Depends on** | None | Phase 1 |
| **Run** | Sequential | Sequential |
| **Gate** | Tests for both client kinds: each model, the header sent, the label check, an undeclared format, and a plan store that does not grow | The example has two fewer operations, and both type checkers infer each model |
| **Breaks** | Nothing | `feed` and `linked` become formats of `active` and `retrieve` |

## §5 - Risks and Open Questions

| Risk | Mitigation |
|---|---|
| Two ways to do one thing | The guide says when to use each: a format for the same arguments, an operation for different ones |
| The saving does not justify a public class | Stop after Phase 2 if the NWS example is not simpler |

**Open question: is this worth building for two pairs of operations?** Only the
owner can weigh a larger interface against repeated declarations. Default:
build it, after U-07 and B-03.

## Remarks

The prototype covered the blocking client. The async client and the generated
one follow the same path `(assumption)`.

### Result

Built as designed, for both kinds of client. `.using()` is typed as a plain
call, so a type checker rejects `.pages()` on it. NWS has two fewer operations.
