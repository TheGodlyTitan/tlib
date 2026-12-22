# 020: Method Decorators Proposals

- **Priority:** low. The gain is mostly cosmetic.
- **Status:** implemented 2026-12-21, with the defaults in §5 accepted. See "Result" under Remarks.
- **Follows:** [019, one decorator for both modes](../019-unified-operation/proposal.md)

## Overview

Nearly every operation names its HTTP method through an extra import:
`@operation(OpMethod.GET, "/path")`. A decorator per method would be shorter and reads
like the API's own documentation.

**Recommendation: build it with one change.** Put the methods on the decorator that
already exists, as `@operation.get("/path")`, instead of importing a bare `get`. A bare
name clashes with components that define `get` or `delete`. It would break two
declarations in the HTTPBin example.

**The gain is mostly cosmetic.** It removes 21 hand-written lines across eleven examples
and an import from ten of them. It is worth doing only while the examples can change
freely, and skipping it costs nothing.

### Alignment
**Goal:** Let an author write the HTTP method as the decorator's name.
**Done when:** `operation.get`, `post`, `put`, `patch` and `delete` give the same operation as the general form; both type checkers reject a misspelled option; an editor completes the methods and their options; every example uses them except for `HEAD`.
**Assumptions:** Proposal 019 is built first. The design also works if it is not.

## §1 - Current State Summary

Paths are from the repository root. Counts were taken on 2026-12-21.

`operation` takes the method first, as an `OpMethod` or a string
(`endpoint/src/endpoint/operations/decorators.py:26`). The examples contain 187
declarations, 61 of them written by `endpoint.twin`. Two use `HEAD`, which are one
declaration and its twin. The rest use the five common methods. None uses `OPTIONS` or a
custom method.

| # | Finding | Evidence |
|---|---|---|
| 1 | Every example imports `OpMethod`, almost always to name one of five methods | 185 of 187 declarations |
| 2 | Longer paths wrap only because of the prefix | 25 lines were saved by unwrapping, 4 of them generated |

This works, and is sound. The method also decides whether a call may be retried without an
idempotency key: `GET`, `PUT`, `DELETE`, `HEAD` and `OPTIONS` may, `POST` and `PATCH` may
not (`endpoint/src/endpoint/messages/method.py:28`). Whatever the spelling, the method
must stay visible.

## §2 - Principle Evaluations

| Criterion | Today | Proposed | Why |
|---|---|---|---|
| The HTTP method is visible | meets | meets | `operation.patch` is as clear as `OpMethod.PATCH` |
| Short to write and import | partially meets | meets | `OpMethod` leaves ten of eleven examples |
| Safe from name clashes | meets | meets | `operation.delete` still works below a method called `delete` |
| One way to do a thing | meets | partially meets | The general form remains, for unusual methods |
| Easy to find in an editor | partially meets | meets | `operation.` lists exactly the five methods |
| Defaults visible in an editor | meets | partially meets | The options show as `status: int \| None = ...`, without the default |

## §3 - Proposed Upgrade

### The syntax

```python
class Servers(Namespace[Server]):
    @operation.get("/{server_id}")
    def retrieve(self, server_id: str) -> Server: ...


class AsyncServers(AsyncNamespace[Server]):
    @operation.get("/{server_id}")
    async def retrieve(self, server_id: str) -> Server: ...


@operation("PURGE", "/cache")    # any other method, as today
```

### Shape

`operation` becomes an instance of a small class. Calling it does what it does today, and
each method passes its name on:

```python
class OperationDecorator:
    def __call__(self, method: str | OpMethod, path: str = "/", ...) -> Declarator: ...

    def get(
        self, path: str = "/", **options: Unpack[OperationOptions],
    ) -> Declarator:
        """Declare a ``GET`` call. Takes what `operation` does."""
        return self(OpMethod.GET, path, **options)
```

`OperationOptions` is a `TypedDict` of the eleven options that follow the path, as
`ClientOptions` is for clients. One new test compares it with the general signature, so
the two cannot drift. The package grew by 61 lines in the prototype.

### Which methods

- **GET, POST, PUT, PATCH, DELETE:** yes.
- **HEAD and OPTIONS:** no. The examples have one hand-written `HEAD` and no `OPTIONS`.
  The general form covers both.
- **No `update`.** It is not an HTTP method. `PUT` replaces a resource and may be
  retried. `PATCH` changes part of one and is not retried without an idempotency key.
  `update` would hide which one is sent.

### Where the names live

| Option | Works after a method of the same name | New imports | `endpoint.twin` if 019 is rejected |
|---|---|---|---|
| Bare `@get` | **No** | One per method used | Needs new rules for `async_get` |
| Namespace `@http.get` / `@aio.get` | Yes | One. `http` is also a standard-library module | Needs a new rule for `aio` |
| **`@operation.get`** | Yes | **None** | Works unchanged: `async_operation.get` becomes `operation.get` |

In a class body, a method called `delete` replaces an imported `delete` for every line
below it:

```python
class Customers(Namespace[Customer]):
    @delete("/{customer_id}")
    def delete(self, customer_id: str) -> Deleted: ...

    @delete("/all")               # TypeError: 'Operation' object is not callable
    def clear(self) -> None: ...
```

Python raises this while the class is defined, and both checkers report it. Still, valid
code would depend on the order of its methods. Four examples define an operation named
after a method: HTTPBin, JSONPlaceholder, Minecraft and Stripe. In HTTPBin, `form` and
`upload` come after `post` and would break.

### If proposal 019 is not built

The same class serves both decorators, giving `@async_operation.get("/path")`. Neither
`@async_get` nor `@aio.get` is needed. `@async_get` adds five more names. `@aio.get` adds
a second namespace that must be kept apart from the first.

### Rules for each method

**Allow everything the general form allows, with no extra errors.**

- **A type error is not possible.** The decorator's type keeps a function's parameters as
  a whole. It cannot say that none of them may be a body.
- **A runtime error would be wrong.** HTTP gives a body on `GET` no general meaning but
  does not forbid it (RFC 9110, section 9.3.1), and some search APIs require one.
  Endpoint sends one today, which was confirmed with a mock transport.
- A rule that applied to `operation.get` but not to `operation(OpMethod.GET)` would make
  the wrappers behave differently.

### Before and after

| Example | Lines before | Lines after | `OpMethod` import |
|---|---|---|---|
| Congress, the most complex API | 1,920 | 1,911 | removed |
| Minecraft, with its twin | 1,242 | 1,236 | removed |
| GitHub, with its twin | 564 | 562 | removed |
| NWS | 356 | 353 | removed |
| Stripe | 370 | 369 | removed |
| HTTPBin, with its twin | 296 | 296 | kept, for `HEAD` |

FRED, Open-Meteo, PokéAPI and Scrydex each lose one line, and JSONPlaceholder none. The
"before" code below assumes proposal 019. From Congress:

```python
# before
@operation(
    OpMethod.GET, "/{congress}/{bill_type}", next_page=next_link,
)
def by_type(self, congress: Annotated[int, Path()], ...) -> BillPage: ...

# after
@operation.get("/{congress}/{bill_type}", next_page=next_link)
def by_type(self, congress: Annotated[int, Path()], ...) -> BillPage: ...
```

From Minecraft:

```python
# before
@operation(
    OpMethod.POST,
    "/{server_id}/restart",
    status = 202,
    retry  = False,
)

# after
@operation.post(
    "/{server_id}/restart",
    status = 202,
    retry  = False,
)
```

From Stripe:

```python
# before
@operation(OpMethod.DELETE, "/{customer_id}")
def delete(self, customer_id: str) -> Deleted: ...

# after
@operation.delete("/{customer_id}")
def delete(self, customer_id: str) -> Deleted: ...
```

**What an author must learn.** No new import. Five attributes replace `OpMethod` for
everyday work, and `OpMethod` remains for the rest.

### Evidence

Built on top of the 019 prototype, in a scratch copy, with all 185 declarations
converted. Environment: mypy 2.5.0 with the project's strict settings, pyright 1.1.414 in
`standard` mode.

| Check | Result |
|---|---|
| mypy and pyright, for Python 3.12, 3.13 and 3.14 | 0 errors over the package and 11 examples |
| Uses that must fail | 7 of 7 caught by both checkers: a misspelled option, a wrong option type, `operation.update`, a method given twice, a missing call, the clash above, and a wrong argument to the operation |
| Test suite, Python 3.12 and 3.14 | 1,099 pass. The 4 failures are the same as in 019 |
| `ruff` | Clean on `src`, `tests` and `examples` |

What pyright's language server showed. Pylance is built on pyright but was not tested
itself.

| In an editor | `operation.get` | `partial(operation, OpMethod.GET)` |
|---|---|---|
| Completing the name | `operation.` lists `get`, `post`, `put`, `patch`, `delete` | An ordinary variable |
| Hover | A method, with its docstring | `partial[Declarator]`, with no help |
| Signature and option names | All twelve | All twelve |
| Default values | Shown as `...`, except for `path` | Shown as `...` |

### Rejected alternatives

| Alternative | Why it lost |
|---|---|
| Leave it as it is | Tolerable. It loses only on reading and writing, which is why this ranks low |
| Bare `get`, `post` and so on | Clashes with operations of the same name |
| A separate namespace | A second thing to import and name, for the same result |
| `functools.partial`, one line per method | Types correctly, but an editor shows no documentation |
| Repeat all the options on each method | Shows defaults, but keeps six copies of one signature |

### Excluded on purpose

- **Method-specific behaviour**, such as `status=201` for `post`. A wrapper that does more
  than name the method is no longer a wrapper.
- **`operation.head` and `operation.options`**, until an SDK needs them often.
- **Removing `OpMethod`.** The general form, `request()` and the retry rules use it.

**Cost.** Two spellings for a common call, and `operation` stops being a plain function:
`inspect.isfunction(operation)` becomes false.

## §4 - Upgrade Roadmap

| Field | Phase 1: the methods | Phase 2: examples and docs |
|---|---|---|
| **Goal** | The five methods exist and are tested | Everything a reader copies uses them |
| **Touches** | `operations/decorators.py`, a new `operations/options.py`, a test | Eleven examples and three twins; `README.md`, `docs/getting-started.md`, `docs/operations.md`, `docs/execution.md`, `docs/reference.md`, and the components, models and pagination guides; the changelog |
| **Depends on** | Proposal 019, Phase 2 | Phase 1 |
| **Run** | Sequential | Sequential |
| **Gate** | `operation.get("/x")` builds the same operation as `operation(OpMethod.GET, "/x")`; the options match; both checkers catch the seven bad uses | Both checkers and the suite pass; `endpoint.twin --check` passes; `OpMethod` remains in the examples only for `HEAD` |
| **Breaks** | Nothing | Nothing. The general form keeps working and is not deprecated |

Building this after 019 means each awaited declaration can be edited once if the two ship
together.

## §5 - Risks and Open Questions

| Risk | Mitigation |
|---|---|
| Two spellings spread through one SDK | The guide says to use the named methods, and the general form only for other methods |
| `OperationOptions` drifts from `operation` | The new test compares names and types |

1. **Is a mostly cosmetic change wanted?** Only the owner can weigh nicer reading against
   a second spelling. Default: build it, but only together with 019 and before `0.1.0`.
2. **Is `@operation.get` acceptable instead of the bare `@get` in the request?** It is
   longer, and the choice is one of taste once the clash is known. Default: yes.

## Remarks

- **Result.** Both phases are in the code, with both defaults in §5 accepted, landed
  together with 019. The suite gives 1,112 passed on Python 3.12 and 3.14, and both
  checkers catch the seven bad uses. In the examples `OpMethod` remains only for
  HTTPBin's `HEAD`. Endpoint's own tests keep the general form in most places, so both
  spellings stay covered.
- Writing `@operation.get` without calling it is caught by both checkers but not when the
  class is defined. `@operation` has the same gap today.
