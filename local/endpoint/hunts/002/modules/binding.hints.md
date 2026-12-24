# Module: binding.hints

- Stage: verified
- File: endpoint/src/endpoint/binding/hints.py

## binding.hints-01: With an operation named `list`, a class or alias in the component's body is replaced by the module's, or refused

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:139`, `evaluated_annotations`; `:76`, `type_hints`
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_late_annotations.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A component has an operation called `list`, and another annotation says `list[int]`. If the body declares `class Item` and the module also has an `Item`, the response is decoded into the module's class with no error. A `type` alias declared in the body is refused.

- **Actual:** `Item(name='module')` for a server answer `{"id": 7}`; `DefinitionError` for the alias.
- **Expected:** `Books.Item(id=7)`. Python reads an annotation in the class body first, and the same component without the `list` operation does so.
- **Who meets it:** Python 3.14, a `list` operation, and a nested class that shares a module name, or a nested alias. `list` operations are common, the rest is not: low, although the first case is silent.
- **Why it is worth fixing:** a `list` operation is ordinary here, the wrong model is silent, and the fix is confined to the path that already failed once.

### Evidence

Python 3.14.3, no `__future__` import.

```python
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport, Route
from dataclasses import dataclass

@dataclass
class Item:
    name: str = "module"

class Books(Resource):
    PATH = "/b"
    @dataclass
    class Item:
        id: int = 0
    type One = Item
    @operation.get("/")
    def list(self) -> dict: ...
    @operation.get("/1")
    def one(self, ids: list[int] | None = None) -> Item: ...
    @operation.get("/1")
    def aliased(self, ids: list[int] | None = None) -> One: ...

class Shelf(Resource):           # no `list` operation: Python's own reading
    PATH = "/b"
    @dataclass
    class Item:
        id: int = 0
    @operation.get("/1")
    def one(self, ids: list[int] | None = None) -> Item: ...

class Api(Client):
    HOST = "https://api.test"
    @mount()
    def books(self) -> Books: ...
    @mount()
    def shelf(self) -> Shelf: ...

api = Api(transport=MockTransport([Route.json("GET", "/b/1", {"id": 7})]))
for label, call in (("no list op", api.shelf.one), ("with list op", api.books.one), ("alias", api.books.aliased)):
    try: print(label, "->", call())
    except Exception as e: print(label, "->", type(e).__name__, "|", e)
```

```text
no list op -> Shelf.Item(id=7)
with list op -> Item(name='module')
alias -> DefinitionError | 'Books.aliased' returns 'One', which cannot be resolved at runtime; import it outside TYPE_CHECKING
```

On 3.12 this module cannot be defined without the `__future__` import. With it, a body alias is refused on 3.12 and 3.14 too (`annotates 'k' as 'Kind', which cannot be resolved`).

### Cause

One cause for U-26 and U-27: the fallback does not look names up as Python does.

- `list[int]` fails because `list` is the operation. `annotationlib` then evaluates the whole set without the class body (`evaluated_annotations`), so `Item` is already the module's class when it arrives. A failure from a missing name alone does not do this.
- A body alias is in neither place: the evaluation skipped the body, and `nested` (`hints.py:76`) keeps only values that are a `type`.

### Context

- **Known as U-26 and U-27.** U-30 is the same function with another cause: binding.hints-02.
- **Callers:** `plan_binding`, `resolve_response` (`operations/base.py:174`) and `Mount.resolve_child` (`mounts/declared.py:97`).
- **Same fault elsewhere:** parameters and mount return types go the same way. Under the `__future__` import a module name wins over a body name with or without `list`, as `typing.get_type_hints` does; `test_a_class_in_the_body_fills_only_a_name_the_module_lacks` holds that, so leave it.
- **Must keep working:** `tests/test_late_annotations.py`, `tests/test_hints.py`, `test_a_class_in_the_body_does_not_hide_a_builtin`, and names from an enclosing function.
- **Useful:** `hasattr(type(value), "__get__")` is the rule `names_member` already uses for a member.

### Fix

On 3.14, let `annotationlib` read a class body without the members that hide a builtin type, so `list` is the builtin and everything else is found as usual. Add body aliases to `nested` for annotations written as text.

```python
# in `nested`
        if (isinstance(value, type) or type(value).__name__ == "TypeAliasType")
        and not hasattr(builtins, name)

# imports: CellType and FunctionType from types,
# call_annotate_function from annotationlib
def evaluated_annotations(fn):
    if sys.version_info >= (3, 14):
        annotate: Any = getattr(fn, "__annotate__", None)
        if annotate is None:
            return get_annotations(fn, format=Format.FORWARDREF)
        return call_annotate_function(without_members(annotate), Format.FORWARDREF)
    return dict(fn.__annotations__)

def without_members(annotate):
    names = annotate.__code__.co_freevars
    if "__classdict__" not in names:
        return annotate
    cells = list(annotate.__closure__)
    at    = names.index("__classdict__")
    # Only what hides a builtin type: a marker may use a function of the body.
    body  = {
        name: value for name, value in cells[at].cell_contents.items()
        if not (hasattr(type(value), "__get__")
                and isinstance(getattr(builtins, name, None), type))
    }
    cells[at] = CellType(body)
    return FunctionType(
        annotate.__code__, annotate.__globals__, annotate.__name__,
        annotate.__defaults__, tuple(cells),
    )
```

- **Tried:** yes. The script gives `Books.Item(id=7)` twice, and body aliases resolve on 3.12 and 3.14. Suite 3023 and 3031 passed; ruff, mypy, pyright (both) clean.
- **Behavior changes:** on 3.14 the body's class wins in these components; body aliases are accepted.
- **Trade-offs:** rebuilds `__annotate__`, on the fallback path only. Under the `__future__` import a module name still wins. A body alias that itself writes `list[Item]`, in a component with a `list` operation, is still refused, because Python evaluates it in the class body.
- **Rejected:** putting `nested` above the module's names: the class has already been evaluated to the module's before `known` is read. Removing every member that has `__get__`, as first sketched: it removes functions of the body, so an `encoder=` naming one raised a bare `TypeError: 'ForwardRef' object is not callable`, or silently used a module function or builtin of the same name.

### Test

In `endpoint/tests/test_late_annotations.py` (3.14): with a `list` operation, a body class that shares a module name is the one returned, and a body `type` alias resolves. In the same file, with `response=`, an unreadable return and `Query(encoder=fmt)` naming a function of the body, `fmt` is the one used. In `tests/test_generics.py`, a body alias under the `__future__` import.

### Verified

- Ran the script on 3.14, and on 3.12 where it cannot be defined without the `__future__` import. Ran nine forms on both Pythons, with and without that import: body class, quoted annotations, body alias plain and quoted, body helpers in a marker, and an operation named `date`.
- On 3.12 and under the import, only the body aliases change with the fix. A quoted `-> "Item"` is the module's class before and after, as `typing.get_type_hints` reads it.
- The first fix broke three inputs that work today on 3.14 (see **Rejected**). Replaced it with the narrower filter, which changes none of them, and reran the suite, the linters, an enclosing function's local and a generic component.

## binding.hints-02: A decorated operation silently uses a class from the decorator's module

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:82`, `type_hints`
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_generics.py`
- Depends: none
- After: none
- Question: Today an annotation the decorated function wrote is looked up in the decorator's module before the component's body, when the function's own module cannot resolve it. Stop looking there (a), only put the body's classes above the decorator's names (b), or leave it (c)? (a) refuses, with `DefinitionError`, code that works today: a name imported under `TYPE_CHECKING` that the decorator's module imports for real, even when it is the very class meant, and the `g: Theirs` of `test_a_wrapped_declaration_is_read_in_its_own_module`. (b) changes only which class wins where both the body and the decorator's module have the name, passes the whole suite, and leaves the decorator's class used silently where the body has none. Recommended: (a). Endpoint cannot tell the right class from a namesake, no type checker reads the decorator's module, and the error says to import the name.
- Note: none
- Verdict: confirmed

### Problem

A return type is imported only under `TYPE_CHECKING`, and the operation has a `functools.wraps` decorator from a module that has a class of the same name. The response is decoded into the decorator's class. A class in the component's body loses to it too.

- **Actual:** `Book(cached=False)` for a server answer `{"id": 7}`.
- **Expected:** `DefinitionError`, as without the decorator, or `Shelf.Book` for the body's class.
- **Who meets it:** an SDK with its own decorator whose module shares a type name. Unusual and silent: low.
- **Why it is worth fixing:** the wrong class is used with no error, and the fix is a few lines. The cost is what the question states.

### Evidence

`deco2.py`:

```python
import functools
from dataclasses import dataclass

@dataclass
class Book:
    cached: bool = False        # the decorator module's own `Book`

def traced(fn):
    @functools.wraps(fn)
    def inner(*args, **kwargs):
        return fn(*args, **kwargs)
    return inner
```

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport, Route
from deco2 import traced
if TYPE_CHECKING:
    from models import Book

class Books(Resource):
    PATH = "/b"
    @operation.get("/1")
    @traced
    def one(self) -> Book: ...

class Shelf(Resource):
    PATH = "/b"
    @dataclass
    class Book:
        id: int = 0
    @operation.get("/1")
    @traced
    def one(self) -> Book: ...

class Bare(Resource):
    PATH = "/b"
    @operation.get("/1")
    def one(self) -> Book: ...

class Api(Client):
    HOST = "https://api.test"
    @mount()
    def books(self) -> Books: ...
    @mount()
    def shelf(self) -> Shelf: ...
    @mount()
    def bare(self) -> Bare: ...

api = Api(transport=MockTransport([Route.json("GET", "/b/1", {"id": 7})]))
for label in ("bare", "books", "shelf"):
    try: print(label, "->", getattr(api, label).one())
    except Exception as e: print(label, "->", type(e).__name__, "|", e)
```

```text
bare -> DefinitionError | 'Bare.one' returns 'Book', which cannot be resolved at runtime; import it outside TYPE_CHECKING
books -> Book(cached=False)
shelf -> Book(cached=False)
```

Python 3.12.10 and 3.14.3 print the same.

### Cause

The first pass fails, and `known` (`hints.py:80-86`) then holds the wrapper's globals, which `fn.__globals__` names, above the body's classes. `get_type_hints` itself reads only the wrapped function's module. Parameters are read the same way.

### Context

- **Known as U-30.** The wrapper's module was kept on purpose by e1a52d1, hunt 001's binding.hints-02.
- **Callers:** as binding.hints-01.
- **Same fault elsewhere:** parameter annotations, where the wrong class could also carry or drop a marker.
- **Must keep working:** a decorator that sets an annotation itself, naming its own module's type; `Local` read in the wrapped module.
- **Useful:** `written_annotations(unwrap(fn))` tells what the function wrote.

### Fix

Read the wrapper's module only for an annotation the decorator changed.

```python
    inner    = unwrap(fn)
    theirs   = written_annotations(inner)
    known    = {
        **nested,
        **getattr(inner, "__globals__", {}),
        **enclosed_names(fn),
        **scope,
    }
    ...
        # What a decorator wrote itself is read in its module as well.
        names = known
        if texts[name] != theirs.get(name):
            names = {**getattr(fn, "__globals__", {}), **known}
        ...                         # `globalns = names`
```

- **Tried:** yes, alone and on top of binding.hints-01. `books` raises and `shelf` gives `Shelf.Book(id=7)`. Only `test_a_wrapped_declaration_is_read_in_its_own_module` fails, as the question says, on 3.12 and 3.14. ruff, mypy, pyright clean.
- **Behavior changes:** an annotation that only the decorator's module could resolve raises `DefinitionError`.
- **Trade-offs:** that includes working code where the decorator's module imports the right class and the operation's module imports it under `TYPE_CHECKING` only. It gives `Book(id=7)` today and raises with the fix.
- **Rejected:** dropping the wrapper's globals altogether: breaks a decorator that adds annotations.

### Test

In `endpoint/tests/test_generics.py`: change the test above so `g: Theirs` is set by the decorator, and add that a `TYPE_CHECKING` name the wrapper's module also has raises, and that a body class wins.

### Verified

- Reproduced on 3.12 and 3.14.
- The fix applies and works without binding.hints-01, so **Depends** is now `none`. Wrapped a line the sketch left too long for ruff.
- Tried option (b): the whole suite passes on 3.14, `shelf` gives `Shelf.Book(id=7)` and `books` still gives the decorator's class. Added the working code that (a) refuses to the question and **Trade-offs**.

## binding.hints-03: Under `from __future__ import annotations`, an encoder defined in the class body is silently replaced by a builtin or module function of the same name

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:62`, `type_hints`
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_generics.py`, `endpoint/docs/operations.md`
- Depends: none
- After: none
- Question: Today, under `from __future__ import annotations`, a marker's function is looked up in the module and builtins only: a namesake there is used silently, and a function only in the class body raises `DefinitionError`. Read the body's plain functions first (a), say in the operations guide that an encoder belongs at module level (b), or both? (a) changes which function is called where a method and a module function or builtin share a name and the module's was meant, although without the `__future__` line the method already wins. (b) leaves the wrong function in use. Recommended: (a), it is what Python does without that line, and an operation called `list` is not a plain function, so it hides nothing
- Note: none
- Verdict: confirmed

### Problem

A resource defines a function `shout` in its body and names it in `Query(encoder=shout)`. The module also has a `shout`, or the name is a builtin such as `format`.

- **Actual:** the other function is used, and the request goes out with wrong text.
- **Expected:** the function of the class body, which is used without the `from __future__` line, on 3.12 and 3.14 both.
- **Who meets it:** nobody was found: it takes the `from __future__` line, an encoder in the class body, and a second function of the same name.

### Evidence

```python
from __future__ import annotations
from typing import Annotated
from endpoint import Client, Query, Resource, Response, mount, operation
from endpoint.testing import MockTransport

def shout(value): return "module-" + value

class Books(Resource):
    def format(value): return "class-" + value
    def shout(value): return "class-" + value

    @operation.get("/a")
    def a(self, q: Annotated[str, Query(encoder=format)]) -> int: ...
    @operation.get("/b")
    def b(self, q: Annotated[str, Query(encoder=shout)]) -> int: ...

class Api(Client):
    @mount()
    def books(self) -> Books: ...

def answer(request):
    print(request.url, request.params)
    return Response(200, {}, b"1", request)

api = Api("https://h.test", transport=MockTransport(fallback=answer))
api.books.a("x"), api.books.b("x")
```

```text
https://h.test/a (('q', 'x'),)
https://h.test/b (('q', 'module-x'),)
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same. Without the first line of the script, both are `class-x`, on 3.12 and 3.14.

A function that is only in the class body is refused today, visibly.

### Cause

The `from __future__` line turns the annotation into text, and Python's `get_type_hints` reads text with the module's names only. The class's own names are deliberately left out of the second reading, where an operation called `list` would hide the type.

### Context

- **Callers:** every operation and mount
- **Same fault elsewhere:** `style=` and any other marker argument that names something in the class body
- **Must keep working:** an operation called `list`, `type` or `format` must not hide the builtin in an annotation: `tests/test_late_annotations.py`
- **Useful:** none

### Fix

Give the first reading the plain functions of the class body, leaving out one named after a builtin type.

```python
# hints.py, `type_hints`; `FunctionType` from `types`
    body = {
        name: value for name, value in getattr(owner, "__dict__", {}).items()
        if isinstance(value, FunctionType)
        and not isinstance(getattr(builtins, name, None), type)
    }
    try:
        hints = get_type_hints(
            fn, localns={**body, **scope} or None, include_extras=True,
        )
```

In the guide, after the `encoder=` paragraph: "Under `from __future__ import annotations`, define the function at module level if another annotation of that operation cannot be resolved."

- **Tried:** the code, yes: the script sends `class-x` twice, an encoder only in the body works, a method named `date` does not break `-> date | None`, and the full suite passes on 3.14 and 3.12 (with the other fixes of this batch). The guide sentence, no
- **Behavior changes:** the class's function is used; a body-only encoder no longer raises
- **Trade-offs:** partial: where another annotation cannot be resolved (a `TYPE_CHECKING` return with `response=`), the second reading still takes the module's function
- **Rejected:** putting the functions above the module's names in the second reading too: an annotation that shares a method's name would then find the method in every pass, and be refused

### Test

In `endpoint/tests/test_generics.py`, which has the `__future__` import: an encoder of the class body named `format` is the one used, and so is one that only the body has.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Without the `__future__` line it sends `class-x` twice. The hunter said no small change is right and tried none. Tried one, and it works for the common case, so rewrote **Fix**, **Files**, the question and the test. Also found that a body-only encoder is refused today. Low stands: no caller is known.

## binding.hints-04: No test guards reading a name from the function a resource is declared in

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/binding/hints.py:153`, `enclosed_names`
- Files: `endpoint/tests/test_late_annotations.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

On Python 3.14, a resource declared inside a function can name a local of that function in quotes, as long as another annotation of the same method names it without quotes: Python keeps the local only then. `enclosed_names` makes that work.

- **Actual:** with that call removed from `type_hints` the whole suite still passes (3031 passed), and the script below fails with `DefinitionError`.
- **Expected:** a test that fails.
- **Who meets it:** whoever changes `type_hints` next.

### Evidence

```python
from typing import Annotated
from endpoint import Client, Query, Resource, Response, mount, operation
from endpoint.testing import MockTransport

def make():
    Word = Annotated[str, Query()]

    class Books(Resource):
        @operation.get("/books", response=int)
        def find(self, word: "Word", more: Word = "y") -> "Nowhere": ...

    return Books

Books = make()

class Api(Client):
    @mount()
    def books(self) -> Books: ...

def answer(request):
    print(request.url, request.params)
    return Response(200, {}, b"1", request)

Api("https://h.test", transport=MockTransport(fallback=answer)).books.find("x")
```

```text
https://h.test/books (('word', 'x'), ('more', 'y'))
```

Python 3.14.3, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. On 3.12 it is a `DefinitionError`, as documented: only 3.14 keeps these names.

### Cause

The tests of late annotations declare no quoted local beside a return that cannot be resolved, which is the one case that needs it.

### Context

- **Callers:** `type_hints` at `binding/hints.py:84`
- **Same fault elsewhere:** none
- **Must keep working:** none
- **Useful:** `test_a_name_an_enclosing_function_never_assigns` is the closest test

### Fix

Add the test.

```python
# `endpoint/tests/test_late_annotations.py`
@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_quoted_name_of_an_enclosing_function_is_read():
    Word = str

    class Books(Resource[Book]):
        @operation.get("/", response=Book)
        def find(self, word: "Word", more: Word = "y") -> "Nowhere": ...  # noqa: F821

    assert serve(Books, b'{"id": 1}').c.find("x") == Book(1)
```

- **Tried:** yes. It passes on the real code and fails without the `enclosed_names(fn)` line (3.14), skips on 3.12, and ruff passes
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

The test above. `more: Word`, unquoted, must stay: without it the name is not kept and the test fails on the real code.

### Verified

Ran the script: it sends both values on 3.14 and raises `DefinitionError` on 3.12, as said. Removed the line in a scratch copy and ran the whole suite on 3.14: 3031 passed, 1 skipped, 8 xfailed. Corrected **Problem**, which left out the need for the unquoted use, and wrote the test in place of a placeholder.

## Checked

- `enclosed_names` is needed, so it stays. With its line removed the full suite still passes on 3.12 and 3.14, but on 3.14 an operation whose return cannot be resolved and whose parameter is `list["Local"]` or `"Local"`, `Local` being an alias in an enclosing function, is then refused; today it resolves. That holds with binding.hints-01 applied too.
