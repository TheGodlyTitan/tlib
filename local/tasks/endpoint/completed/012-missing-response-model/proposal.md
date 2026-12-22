# 012: Refuse an operation with no response model

- **Priority:** medium
- **Status:** proposed 2026-12-21

## Problem

`src/endpoint/components/__init__.py:15` says that in `Namespace[Server]` the type
argument is "the component's default response model, used by any operation that
declares none of its own". Nothing reads it. Only the `MODEL` attribute is used
(`src/endpoint/operations/base.py:137`).

An author who trusts the documentation and leaves out a return annotation gets
`None`, and the body is discarded:

```python
class N(Namespace[dict]):
    @operation(OpMethod.GET, "/")
    def go(self): ...

api.n.go()    # None, though the API returned {"a": 1}
```

`resolve_response` already refuses an annotation it cannot resolve, because that
"would otherwise discard the body in silence". A missing one has the same effect.

## Examples affected

Every example writes the type argument, so every example teaches it. None hits
the bug, because all of them annotate every operation.
[httpbin](../../httpbin.md) shows the confusion: `AsyncNamespace[Response]` is
declared for components that return almost everything except a `Response`.

## Proposed change

1. In `plan_for`, raise `DefinitionError` when an operation has no `response=`, no
   return annotation and no component `MODEL`. The message names the operation and
   suggests `-> None` for one that returns nothing.
2. Correct the module docstring: the argument tells a reader what the component is
   about, and `MODEL` sets the default.

An explicit `-> None` still means "no body", since Endpoint can tell the two apart.
This involves no API's details.

## Alternatives

- **Leave it to each example.** A missing annotation gives no signal at all.
- **Make the argument the default model, as documented.** Then a forgotten `list`
  annotation on `Namespace[Server]` decodes a page as one `Server`. It also needs
  code to read type arguments through shared base classes. An error is safer.
- **Correct the documentation only.** The body is still discarded silently.
- **Remove the type argument.** Cleaner, but it changes every component in every
  client.

## Compatibility

An operation without an annotation now raises on its first call instead of
returning `None`. The fix is to add `-> None`. No example or test in the repository
depends on the old behaviour: all 675 tests passed with the check applied temporarily
from outside the source.

## Review

**Overall:** proceed. The bug is confirmed, the fix is small and the alternatives are
judged correctly.

Paths are relative to `endpoint/`.

### Recommendations

#### Raise when nothing declares a response model

- **Verdict:** accept
- **Reason:** I reproduced the silent `None`. `resolve_response`
  (`src/endpoint/operations/base.py:93`) returns `None` for a missing annotation and
  `NoneType` for `-> None`, so the two can be told apart. `plan_for` is the right
  place: a check at class definition would wrongly reject a shared base class whose
  subclasses set `MODEL`. With the check applied to a copy of the package, the
  suite (without `test_docs.py`) and strict `mypy` passed.
- **Change:** none. Raise when `model is None`, just after line 137.

#### Correct the module docstring

- **Verdict:** accept
- **Reason:** nothing reads the type argument, and
  `src/endpoint/components/__init__.py:15` says otherwise. This is the only place
  that makes the claim; `BaseComponent` and `docs/operations.md` describe `MODEL`
  correctly.
- **Change:** none

### Required cascading changes

- `resolve_response`'s docstring (`src/endpoint/operations/base.py:96`) and
  `plan_for`'s `Raises` section: mention the new error.
- `docs/operations.md`: add one line under "Response models" saying that an operation
  with none of the three raises `DefinitionError`, and that `-> None` means no body.
- `tests/test_declarations.py`: test a missing annotation, `-> None`, and a missing
  annotation with `MODEL` set.
- `CHANGELOG.md`: list it as a change that may break existing code.

### Out of scope

- Correcting `AsyncNamespace[Response]` in the httpbin example. It has no effect at
  run time.
- Finding broken declarations before the first call. Every `DefinitionError` raised
  from a plan has this limit, so it is a separate question.

### Conflicts and dependencies

- Do it before **008**, whose walks need a page model.
- **014** also edits `operations/base.py`, in a different part.

### Open questions

- None.
