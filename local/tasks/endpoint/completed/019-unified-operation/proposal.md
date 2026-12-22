# 019: Unified Operation Proposals

- **Priority:** medium. Cheapest before `0.1.0`, because it removes public names.
- **Status:** implemented 2026-12-21, with the defaults in §5 accepted. See "Result" under Remarks.
- **Followed by:** [020, method decorators](../020-method-decorators/proposal.md)

## Overview

Endpoint has two operation decorators, `@operation` for blocking components and
`@async_operation` for awaited ones. The component's base class already says which mode
applies, so the author states it twice and gets a `DefinitionError` when the two disagree.

**Recommendation: build one decorator, with a change to the idea.** `@operation` should
take its mode from the **component**, not from `def` or `async def`. Going by the keyword
would reject 63 of the 91 awaited declarations in the examples, which are written with a
plain `def`, as the documentation allows.

**Do not build one declaration for both modes yet.** The recorded reason against it no
longer holds: an encoding that is not in the record passes mypy and pyright. It still
cannot express a component method that calls other operations, which Endpoint documents
as a feature.

The gain is modest. No example gets shorter, and result types stay the same. Authors
learn one decorator instead of two, one kind of mistake disappears, and two silent
mistakes become errors.

### Alignment
**Goal:** Find out whether one decorator can replace two, and whether one declaration can serve both modes.
**Done when:** `@operation` works on all four component bases; mypy and pyright infer the same types as today in `typecheck.py`; `async_operation` is gone from the package, examples and docs; an `async def` on a blocking component, and a component mounted on a client of the other mode, each raise `DefinitionError`.
**Assumptions:** `0.1.0` is still unpublished, so a public name can be removed without a deprecation.

## §1 - Current State Summary

Paths are from the repository root. Counts were taken on 2026-12-21.

### How the mode is chosen

- `operation` returns an `Operation` and `async_operation` an `AsyncOperation`
  (`endpoint/src/endpoint/operations/decorators.py:26`, `:131`). Their 13 parameters are
  the same.
- Each class checks its owner while the component is being defined, and raises
  `DefinitionError` on the wrong base (`endpoint/src/endpoint/operations/blocking.py:39`,
  `endpoint/src/endpoint/operations/awaited.py:39`).
- An awaited operation may be written `def` or `async def`. `AsyncDeclarator` unwraps the
  coroutine that `async def` adds
  (`endpoint/src/endpoint/operations/declarator.py:16`).
- Binding, planning and response handling do not depend on the mode. One line in
  `plan_for` reads it, from the component
  (`endpoint/src/endpoint/operations/base.py:249`).

### Problems

| # | Finding | Evidence |
|---|---|---|
| 1 | The mode is stated twice, and only one statement carries information | The base class alone decided the mode in the prototype, and every example worked |
| 2 | `async def` under `@operation` on a blocking component is accepted. It types as a coroutine but returns the plain value, so `await` fails | Reproduced |
| 3 | A component can be mounted on a client of the other mode. Calling a `Namespace` on an `AsyncClient` fails with `AttributeError: 'coroutine' object has no attribute 'response'` | Reproduced. `Mount.__get__` never compares modes (`endpoint/src/endpoint/mounts/mount.py:117`) |
| 4 | The reason recorded for "Two declaration trees" is wrong | See below |

### What is recorded about one declaration

The decision is in `endpoint/docs/execution.md:36-54`, and in `issues.md` entry 1 at
commit `42cb85f`. That development folder is deleted in the working tree. It says neither
checker can express one declaration for both modes, and lists three encodings. The
prototypes were not kept, so only the table shows what was tried.

"Mode as a class type parameter" is listed as failing because "the parameter is inert".
The parameter is not inert if `__get__` is **overloaded on the type of the instance**.
The table does not mention that.

### What is sound

`endpoint.twin`, the shared engine, and the separate `PagedCall` and `AsyncPagedCall`
types all work as intended. This proposal leaves them alone.

## §2 - Principle Evaluations

"A" is one decorator. "B" is one declaration for both modes.

| Criterion | Today | A, proposed | B | Why |
|---|---|---|---|---|
| Result types are exact in both modes | meets | meets | meets | All 38 `reveal_type` results are the same under A. B adds the mode to component names, such as `Worlds[Blocking]` |
| Each fact is stated once | violates | meets | meets | The mode is on the base class and again on the decorator |
| A mode mistake is caught early | partially meets | meets | partially meets | Today misses findings 2 and 3. In B, a client declared with the wrong mode passes both checkers |
| Operations with logic can be written | meets | meets | violates | A shared method cannot be both `def` and `async def` |
| An API is declared once for both modes | partially meets | partially meets | meets | `endpoint.twin` still writes the second tree under A |
| Small public surface | partially meets | meets | partially meets | 94 names today and 92 under A. B adds 7 to that |

## §3 - Proposed Upgrade

### The syntax

```python
class Servers(Namespace[Server]):
    @operation(OpMethod.GET, "/{server_id}")
    def retrieve(self, server_id: str) -> Server: ...


class AsyncServers(AsyncNamespace[Server]):
    @operation(OpMethod.GET, "/{server_id}")
    async def retrieve(self, server_id: str) -> Server: ...    # or plain def
```

### Shape

One `Operation` class replaces two. Its `__get__` picks the bound call from the component
it is read through:

```python
@overload
def __get__(self, obj: None, owner: type[Any]) -> Operation[OwnerT, P, T]: ...
@overload
def __get__(self, obj: AsyncComponent, owner: type[Any]) -> AsyncPagedCall[P, T]: ...
@overload
def __get__(self, obj: SyncComponent, owner: type[Any]) -> PagedCall[P, T]: ...
```

`blocking.py` and `awaited.py` keep their sending and paging code, as one helper class
each. `AsyncDeclarator` becomes `Declarator`. `async_operation` and `AsyncOperation` are
removed. The package was 47 lines shorter in the prototype, before the mount check.

### How each kind of result types

Checked with `assert_type` in both checkers. Every row is exact.

| Declared | Blocking | Awaited |
|---|---|---|
| `-> Item` | `Item` | `Coroutine[Any, Any, Item]`, from `def` or `async def` |
| `-> Stream` / `-> AsyncStream` | `Stream` | `AsyncStream` once awaited |
| `-> Response` | `Response` | `Response` once awaited |
| `.pages()` on `Result[list[Item]]` | `Iterator[Result[list[Item]]]` | `AsyncIterator[Result[list[Item]]]` |
| `.items()` | `Iterator[Item]` | `AsyncIterator[Item]` |
| `.using(Format(..., str))` | `str` | `str` once awaited |
| Generic `Listing[Page]` declaring `-> T` | `Page` | `Page` once awaited |

### Detecting the mode

The component decides, so the function is never inspected to choose a mode.

| Case | Result |
|---|---|
| `def` or `async def` on an awaited component | Awaited |
| `async def` on a blocking component | `DefinitionError` while the class is defined. New |
| An `async def` wrapped by a plain function | `iscoroutinefunction` reports false, so the check above misses it. The call still blocks and returns the right value |
| `def` returning `Awaitable[X]` or `Coroutine[...]` | Fails on the first call with `ResponseValidationError`, as today. The annotation names the response model, and a coroutine is not one |
| Stub files | Type checkers read the component's base, so either keyword works `(assumption)`: no stub was tested |
| A class that is not a component, mixed into one | Works in either mode when run. Types need it to extend `BaseComponent`, which is not exported today |

### Errors for a mismatch

```text
Servers.retrieve is declared `async def` on a blocking component; write `def`, or
declare the component as AsyncNamespace/AsyncResource

@namespace 'servers' mounts AsyncServers, which is awaited, on Shop, which is not
```

The first replaces both current `check_owner` messages. The second is new. It is raised
when the mount is first read, because the child class cannot be resolved earlier.

A type checker reports neither at the declaration, which is also true today. It does
report the wrong use that follows, such as a missing `await`.

### `endpoint.twin`

It gets slightly simpler: six rewrite rules instead of seven. The three generated
examples matched their sources. The twin is still needed, because class names, `await`,
stream types and client bases still differ.

### Before and after

| Example | Declarations | Lines edited | Change in length |
|---|---|---|---|
| Congress, the most complex API | 22 | 23 | 0 |
| Minecraft, the most operations | 33 | 35 | 0 |
| GitHub | 10 | 11 | 0 |
| HTTPBin | 18 | 19 | 0 |
| Scrydex | 8 | 9 | 0 |

The other six examples are blocking and do not change. From Congress:

```python
# before
@async_operation(
    OpMethod.GET, "/{congress}/{bill_type}", next_page=next_link,
)
def by_type(self, congress: Annotated[int, Path()], ...) -> BillPage: ...

# after
@operation(
    OpMethod.GET, "/{congress}/{bill_type}", next_page=next_link,
)
def by_type(self, congress: Annotated[int, Path()], ...) -> BillPage: ...
```

From GitHub:

```python
# before
@async_operation(OpMethod.GET, "/", next_page=next_link)
async def list(self, state: ... = "open", ...) -> Result[list[Issue]]: ...

# after
@operation(OpMethod.GET, "/", next_page=next_link)
async def list(self, state: ... = "open", ...) -> Result[list[Issue]]: ...
```

From Minecraft:

```python
# before
@async_operation(OpMethod.DELETE, "/{world_id}", status=204)
def delete(self, server_id: str, world_id: str) -> None: ...

# after
@operation(OpMethod.DELETE, "/{world_id}", status=204)
def delete(self, server_id: str, world_id: str) -> None: ...
```

**For existing code this is cosmetic.** The practical gains are one name fewer to learn,
one fewer `DefinitionError` to meet, and findings 2 and 3 fixed.

### Evidence

The prototype changed a scratch copy of the package, not a small model of it.
Environment: mypy 2.5.0 with the project's strict settings, pyright 1.1.414 in `standard`
mode. mypy and pyright ran for Python 3.12, 3.13 and 3.14. Tests ran on 3.12 and 3.14,
because 3.13 is not installed.

| Check | Today | A |
|---|---|---|
| mypy, package and 11 examples | 0 errors | 0 errors |
| pyright | 0 errors | 0 errors |
| Uses that must fail, caught by both checkers | 10 of 12 | 10 of 12, the same ten |
| Test suite | 1,100 pass, 1 fails | 1,098 pass, 4 fail |

- **The two uses not caught** are an `async def`, and an `-> AsyncStream`, on a blocking
  component. Each raises `DefinitionError` when run: the first while the class is
  defined, the second on the first call.
- **The failure today** is a dead link in `README.md`, already listed in
  `finalization.md`.
- **The three new failures** are expected. Two tests in `test_core.py` require the
  removed mode errors. One requires `docs/reference.md` to list `Declarator`.
- **Editors.** pyright's language server gives the same hover text, completions and
  signatures for operations as today. Pylance is built on pyright but was not tested
  itself.

### One declaration for both modes

This encoding was built far enough to run three examples. The mode is a class parameter,
filled once per client:

```python
class Issues[M: Mode](SharedResource[M, Issue]):
    @operation(OpMethod.GET, "/{number}")
    def retrieve(self, number: int) -> Issue: ...

class GitHubAPI[M: Mode](BaseClient):
    @namespace()
    def repositories(self) -> Repositories[M]: ...

class GitHub(GitHubAPI[Blocking], Client): ...
class AsyncGitHub(GitHubAPI[Awaited], AsyncClient): ...
```

`Operation.__get__` gains overloads for `SharedComponent[Blocking]` and
`SharedComponent[Awaited]`, and one that turns a declared `Stream` into an `AsyncStream`.

| Result | Detail |
|---|---|
| Type checks | 0 errors in mypy and pyright for 3.12, 3.13 and 3.14 |
| Tests | Every behaviour test for GitHub, HTTPBin and Minecraft passes. The six failures beyond A's are three twin checks, which no longer apply, and three layout-rule breaches in prototype files |
| Code removed | 752 generated lines in three examples. Their hand-written modules grow by 13 or 14 lines each |
| Uses that must fail | pyright catches 12 of 13. mypy also reports 12, one of them at the annotation instead of the call |
| Not caught by either | `class Wrong(API[Awaited], Client)`. It blocks, but types as awaited |

What stops it is **operations with logic**, documented in `endpoint/docs/operations.md`:

```python
async def restart_if_online(self, server_id: str) -> ServerJob | None:
    server = await self.retrieve(server_id)
```

A shared class cannot hold this method. Both checkers reject `self.retrieve(...)` when
the mode is open, and one body cannot be both blocking and awaited. The Scrydex SDK has
such a method (`scrydex/src/scrydex/account/namespace.py:73`). `endpoint.twin` handles
them, so it would have to stay, leaving two ways to serve both modes.

### Rejected alternatives

| Alternative | Why it lost |
|---|---|
| Pick the mode from `def` or `async def` | Prototyped. Both checkers reject 63 declarations: 22 in Congress, 33 in Minecraft, 8 in Scrydex. Importing Minecraft and Scrydex also fails |
| Keep both decorators | Tolerable, and every type is right today. It keeps a second name that carries no information, and would double the names proposal 020 adds |
| Keep `async_operation` as an alias | Two names for one thing, for users who do not exist yet |
| Adopt B now | It cannot express operations with logic, so it adds a second mechanism without retiring the first |

### Excluded on purpose

- **One declaration for both modes**, for the reason above. It can be added after
  `0.1.0` without breaking anything, and option A is the dispatch it needs.
- **Merging `Namespace` with `AsyncNamespace`.** The base class now carries the mode.
- **Exporting `BaseComponent`** so two components can share mode-free operations. It
  type-checked and ran in both modes, but nothing needs it yet.

**Cost.** `Operation.__get__` reads the component's kind on each access. A reader must
look at the class line, not the decorator, to see the mode of a plain `def`.

## §4 - Upgrade Roadmap

| Field | Phase 1: mount check | Phase 2: one decorator | Phase 3: correct the record |
|---|---|---|---|
| **Goal** | A component on the wrong kind of client raises `DefinitionError` | `@operation` serves both modes | The docs give the real reason for two trees |
| **Touches** | `mounts/mount.py`, a test | `operations/`, the package exports, `twin.py`, five examples and three twins, `test_core.py` and other tests that use the old name, `README.md`, `docs/reference.md`, `docs/operations.md`, `docs/execution.md`, the changelog | `docs/execution.md`, `README.md`, the docstrings of `operations/__init__.py` and `twin.py` |
| **Depends on** | None | Phase 1, so no mode mistake goes unreported | Phase 2 |
| **Run** | Sequential | Sequential | Sequential |
| **Gate** | Both mismatches raise and the suite passes | Both checkers report 0 errors, `typecheck.py` reveals the same 38 types, and `endpoint.twin --check` passes | No page says one declaration cannot be typed |
| **Breaks** | Only clients that already failed when called | `async_operation` and `AsyncOperation` are removed and `AsyncDeclarator` is renamed. Replace the decorator's name; nothing else changes | Nothing |

## §5 - Risks and Open Questions

| Risk | Mitigation |
|---|---|
| A reader misses that a plain `def` is awaited | Already possible today. The docs can recommend `async def` on awaited components, as GitHub and HTTPBin do |
| A future checker release resolves the `__get__` overloads differently | The examples cover both modes, and CI runs mypy on them. CI does not run pyright, and neither tool reads `typecheck.py` in CI |

1. **Remove `async_operation`, or deprecate it?** Only the owner knows whether anyone
   already uses the package. Default: remove it before `0.1.0`, with a changelog entry.
2. **Leave "one declaration for both modes" unbuilt?** Only the owner can weigh 752
   fewer generated lines against a second mechanism. Default: leave it, and correct the
   recorded reason in Phase 3.

## Remarks

- **Result.** All three phases are in the code, with both defaults in §5 accepted. The
  suite gives 1,112 passed on Python 3.12 and 3.14, the README link having been fixed
  separately. mypy and pyright report 0 errors, and `typecheck.py` reveals the same 38
  types as before. The new checks are `Operation.__set_name__` and `Mount.check_mode`.
  The wording of the mount error differs slightly from the example in §3.
- The package changed during this work: `httpx2` replaced `httpx`. The changes did not
  touch the code studied here, and every result above was rerun on the later version.
- `endpoint/docs/execution.md` says "Two kinds" of mode mismatch are caught early.
  Finding 3 is a third kind, and it is not caught.
