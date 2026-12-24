# Module: operations.blocking

- Stage: verified
- File: endpoint/src/endpoint/operations/blocking.py

## operations.blocking-01: Asking Python for the parameters of `.pages` or `.items` shows only `*args, **kwargs`

- Severity: low
- Type: typing
- Where: `endpoint/src/endpoint/operations/blocking.py:55`, `BlockingOperation`
- Files: `endpoint/src/endpoint/operations/blocking.py`, `endpoint/src/endpoint/operations/awaited.py`, `endpoint/src/endpoint/operations/described.py`, `endpoint/tests/test_pages.py`
- Depends: none
- After: none
- Question: Today `inspect.signature(find.pages)` is `(*args, **kwargs)` and `get_type_hints` raises `NameError`; calls and type checkers are right. Wrap the two methods (a), after which the parameters are right but the return type reads as one page, not an iterator, and reading an operation takes about 5 microseconds instead of 2, or leave it (b)? Recommended: (b), no tool that needs it is known
- Note: none
- Verdict: confirmed

### Problem

A tool reads `inspect.signature` or the type hints of `find.pages` to build a form or a schema.

- **Actual:** the signature is `(*args, **kwargs)`, and reading the hints raises `NameError`.
- **Expected:** the parameters of the operation, as `find` itself reports.
- **Who meets it:** only such a tool, and none is known. A type checker and an editor read the annotations and are right.

### Evidence

```python
import inspect, typing
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport

class Books(Resource):
    @operation.get("/books")
    def find(self, limit: int = 20) -> list[int]: ...

class Api(Client):
    @mount()
    def books(self) -> Books: ...

find = Api("https://h.test", transport=MockTransport()).books.find
for name, call in (("find", find), ("find.pages", find.pages), ("find.items", find.items)):
    print(name, inspect.signature(call))
    try: print("   hints:", typing.get_type_hints(call))
    except Exception as exc: print("   hints:", type(exc).__name__, exc)
```

```text
find (limit: int = 20) -> list[int]
   hints: {'limit': <class 'int'>, 'return': list[int]}
find.pages (*args: 'P.args', **kwargs: 'P.kwargs') -> 'Iterator[T]'
   hints: NameError name 'P' is not defined
find.items (*args: 'P.args', **kwargs: 'P.kwargs') -> 'Iterator[Any]'
   hints: NameError name 'P' is not defined
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`update_wrapper` gives `call` the signature of the declaration. `pages` and `items` are set to plain methods, whose own annotations are type parameters.

### Context

- **Callers:** the walks in `pagination/`
- **Same fault elsewhere:** `operations/awaited.py:55` is the same
- **Must keep working:** `find.pages(...)` itself works
- **Useful:** `update_wrapper`, as used on `call`

### Fix

Give each walk the parameters of `call`, in both `blocking.py` and `awaited.py`.

```python
# operations/described.py
def described(walk: Any, call: Any) -> Any:
    """Return `walk` reporting the parameters of `call`."""
    walked = partial(walk)
    update_wrapper(walked, call, updated=())
    return walked

# in both `bound_call`s, in place of the two `setattr`s
        for name, walk in (("pages", self.walk), ("items", self.walk_items)):
            setattr(call, name, described(walk, call))
```

- **Tried:** yes: the parameters and hints of `find.pages` and `find.items` equal those of `find` on 3.12 and 3.14, the full suite passes (with the other fixes of this batch) and mypy is clean
- **Behavior changes:** what `inspect` reports; `find.pages` is a `partial`, no longer a bound method
- **Trade-offs:** the return type reported is `list[int]`, not `Iterator[list[int]]`; reading `books.find` went from 2.3 to 5.1 microseconds on 3.14
- **Rejected:** setting `__signature__` with the iterator's return type: it has to read the annotations when the operation is read, which would fail for one that names a `TYPE_CHECKING` import and works today

### Test

In `endpoint/tests/test_pages.py`, both modes: the parameters of `find.pages` equal those of `find`.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. The hunter's sketch was not tried and would have evaluated annotations on every read. Replaced it with one that was tried, measured its cost, and completed **Files** and the question.

## Checked

- Every problem looked at here became a finding or proved wrong.
