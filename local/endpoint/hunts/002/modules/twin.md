# Module: twin

- Stage: hunted
- File: endpoint/src/endpoint/twin.py

## twin-01: The twin is written although it cannot work, when an `asyncio` submodule is imported or `aclosing` is reached through an alias

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:143-162`, `awaited_part`
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The converter refuses what has no blocking form, but an import from a submodule of `asyncio` and `c.aclosing` under `import contextlib as c` get through.
The written twin leaves coroutines unawaited or fails when it runs, and `--check` passes.

- **Actual:** `await t.sleep(1)` becomes `t.sleep(1)`, a coroutine nobody awaits, so nothing sleeps.
- **Expected:** a refusal naming the line, as for `import asyncio as aio` and `from contextlib import aclosing` (`twin.py:143-162`).
- **Who meets it:** nothing in the repository, and it takes an unusual import. Low, as hunt 001 rated `import asyncio as aio` (twin-03). Worth fixing because the change is two patterns.

### Evidence

```python
import warnings, gc
from endpoint.twin import write_twin

def show(label, source):
    try:
        body = write_twin(source, "aio.py").split("\n", 1)[1]
    except ValueError as exc:
        print(label, "| refused:", exc)
        return
    made = {}
    try:
        exec(body, made)
        print(label, "| written:", body.splitlines()[-1].strip(), "| go() ->", end=" ")
        value = made["go"]()
        print(type(value).__name__ if hasattr(value, "send") else repr(value))
    except Exception as exc:
        print(type(exc).__name__, exc)

GO = "async def go():\n"

show("asyncio.queues", "from asyncio.queues import Queue\n" + GO + "    q = Queue()\n    q.put_nowait(1)\n    return await q.get()\n")
show("asyncio.tasks as t", "import asyncio.tasks as t\n" + GO + "    return await t.sleep(1, 'slept')\n")
show("builtins.anext", "import builtins\n" + GO + "    return await builtins.anext(builtins.aiter([1]))\n")
show("f = anext", GO + "    f = anext\n    return await f(aiter([1]))\n")
show("c.aclosing", "import contextlib as c\nclass S:\n    def close(self): pass\n" + GO + "    async with c.aclosing(S()):\n        return 1\n")
show("typing.Awaitable x4", "import typing\nclass a: ...\ndef go() -> typing.Awaitable[list[list[list[int]]]]:\n    return 1\n")
```

```text
asyncio.queues | written: return q.get() | go() -> coroutine
asyncio.tasks as t | written: return t.sleep(1, 'slept') | go() -> coroutine
builtins.anext | written: return builtins.anext(builtins.aiter([1])) | go() -> TypeError 'list' object is not an async iterable
f = anext | written: return f(iter([1])) | go() -> TypeError 'list_iterator' object is not an async iterator
c.aclosing | written: return 1 | go() -> TypeError 'contextlib.aclosing' object does not support the context manager protocol (missed __exit__ method) but it supports the asynchronous context manager protocol. Did you mean to use 'async with'?
typing.Awaitable x4 | written: return 1 | go() -> 1
```

Python 3.14.3 and 3.12.10. Only the wording of the `aclosing` TypeError differs. Python also prints `RuntimeWarning: coroutine ... was never awaited` for the first two, left out here.

### Cause

`awaited_part` matches `ImportFrom(module="asyncio")` and `alias(name="asyncio")` exactly, so no submodule, and `contextlib.aclosing` only through the name `contextlib`.

### Context

- Known as U-76, and the `aclosing` part of U-79. The rest of U-79, and U-80, are under Minor.
- **Callers:** `main` and `write_twin`: `python -m endpoint.twin`, documented in `endpoint/docs/guides/extending.md:40-50`; the `--check` test `endpoint/examples/httpbin/tests/test_httpbin.py:371`; `endpoint/tests/test_pages.py:31`.
- **Same fault elsewhere:** `from asyncio.queues import Queue`, `from asyncio.tasks import sleep` and `import asyncio.tasks as t` were run. `import asyncio.tasks` used as `asyncio.tasks.sleep` is refused already.
- **Must keep working:** The twins of `examples/github`, `httpbin` and `minecraft` and of `tests/listings.py`. `import asyncio` alone, a relative `from .asyncio_tools import x`, and `contextlib as c` with `c.suppress`.
- **Useful:** `aclose` is already refused on any object, so refusing `aclosing` the same way follows it.

### Fix

Match `asyncio` by its first part, and `aclosing` as an attribute of anything, as `aclose` already is.

```python
# awaited_part, replacing the asyncio, aclose and aclosing cases
case ast.ImportFrom(module=str(module)) if module.split(".")[0] == "asyncio":
    return "asyncio"
case ast.alias(name=str(name), asname=str(other)) if (
    name.split(".")[0] == "asyncio" and other != name
):
    return "asyncio"
case ast.Attribute(attr="aclose" | "aclosing" as attr):
    return attr
case ast.alias(name="aclosing"):
    return "aclosing"
```

- **Tried:** yes. The submodule and `c.aclosing` lines are refused with their line; see Verified.
- **Behavior changes:** some modules written today are refused: one importing even a harmless name from a submodule (`from asyncio.exceptions import CancelledError` has a working twin, though `from asyncio import CancelledError` is refused already), and one with an attribute of its own called `aclosing`.
- **Trade-offs:** `builtins.anext`, `anext` passed as a value and a deeply nested `typing.Awaitable` still pass (Minor). A coroutine from another library (`from anyio import sleep`) is still unstripped.
- **Rejected:** also tracking `anext` values and dotted `Awaitable`; about 30 lines for spellings nobody is shown to write.

### Test

In `endpoint/tests/test_twin.py`, add each to `test_what_has_no_blocking_form_is_refused_with_its_line`: `from asyncio.queues import Queue`, `import asyncio.tasks as t`, `with c.aclosing(x): pass`.

### Verified

- Ran the script on 3.12 and 3.14: the output is as shown (on 3.12 the `aclosing` TypeError only names the class). With the fix the submodule and `aclosing` lines are refused; `builtins.anext`, `f = anext` and the `Awaitable` line are written as before.
- **Lowered to low and narrowed.** Medium needs a caller, and there is none. The `anext` and `Awaitable` parts, which fail visibly or change no runtime behavior and need the larger code, moved to Minor. Title, Problem, Cause, Context, Fix and Test follow.
- Ran `write_twin` before and after all fixes here over every tracked `.py` file and every Python block of every `.md` file (3393 inputs, 391 written awaited modules): no output changed and nothing was newly refused. `--check` passes for the three examples.
- It stands alone: applied without twin-02, `test_twin.py`, `test_pages.py` and the examples pass (531 passed, 3.14).

## twin-02: Your own function or parameter named `aiter` or `anext` is silently swapped for the builtin, sometimes giving wrong results

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:52`, `REWRITES`
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- After: none
- Question: Today every bare `aiter(` or `anext(` call becomes `iter(` or `next(`, even where the module's own function, parameter, local or import has that name, so the twin calls the builtin: wrong results or a `TypeError`, and `--check` passes. Refuse such modules, which also refuses a few whose twin works today (one scope binds the name and another calls the builtin, `aiter = aiter(source)`, or a field so named beside `await anext(x)`), or change nothing, which costs nothing and leaves your own `aiter` or `anext` silently swapped? Recommended: refuse, since no module in the repository is affected and a visible error is better than a wrong twin.
- Note: none
- Verdict: confirmed

### Problem

A module defines or receives something called `aiter` or `anext` and calls it. The twin calls `iter` or `next` instead, and nothing is reported.

- **Actual:** `def aiter(items): return reversed(items)` gives `[1, 2]` where the source means `[2, 1]`; `anext` forms raise `TypeError`.
- **Expected:** a refusal, as for other things the rewrite would change in meaning (`twin.py:19-23`), or the call left alone.
- **Who meets it:** an SDK author with a helper or parameter of that name; none is in the repository. Unusual use, silent only where the helper returns what `iter` or `next` also accepts: low.

### Evidence

```python
import warnings, gc
from endpoint.twin import write_twin

def show(label, source):
    try:
        body = write_twin(source, "aio.py").split("\n", 1)[1]
    except ValueError as exc:
        print(label, "| refused:", exc)
        return
    made = {}
    try:
        exec(body, made)
        print(label, "| written:", body.splitlines()[-1].strip(), "| go() ->", end=" ")
        value = made["go"]()
        print(type(value).__name__ if hasattr(value, "send") else repr(value))
    except Exception as exc:
        print(type(exc).__name__, exc)

GO = "async def go():\n"

show("def aiter", "def aiter(items):\n    return reversed(items)\ndef go():\n    return list(aiter([1, 2]))\n")
show("def anext", "def anext(queue):\n    return queue.pop()\ndef go():\n    return anext([1, 2])\n")
show("parameter", "def use(anext):\n    return anext()\ndef go():\n    return use(lambda: 'mine')\n")
```

```text
def aiter | written: return list(iter([1, 2])) | go() -> [1, 2]
def anext | written: return next([1, 2]) | go() -> TypeError 'list' object is not an iterator
parameter | written: return use(lambda: 'mine') | go() -> TypeError next expected at least 1 argument, got 0
```

Python 3.14.3 and 3.12.10: the same output.

### Cause

The pattern at `twin.py:52` renames every bare `aiter(` and `anext(` call that does not follow `def `; it cannot tell the builtin from a name the module binds.

### Context

- The owner's decision on functions named `aiter`/`anext`, from twin-02 of hunt 001, whose report accepted it for functions.
- **Callers:** `main` and `write_twin`: `python -m endpoint.twin`, documented in `endpoint/docs/guides/extending.md:40-50`; the `--check` test `endpoint/examples/httpbin/tests/test_httpbin.py:371`; `endpoint/tests/test_pages.py:31`.
- **Same fault elsewhere:** A local variable and `from x import anext` are renamed the same way (run). A method is not broken: `self.anext()` and `P().anext()` are left, and a bare call in a class body reaches the builtin.
- **Must keep working:** A module that only defines `def anext` and never calls it bare is written as today. The twins of `examples/github`, `httpbin` and `minecraft` and of `tests/listings.py`. `p.anext()`, `dict(anext=1)`, `from builtins import anext`.
- **Useful:** none

### Fix

Refuse a bare call of a name the module binds.

```python
# changed_text, after its last loop, before `return found`
own    = bound_names(nodes)
found += [
    f"{name}:{node.lineno}: the twin would call the builtin, not your "
    f"{node.func.id!r}"
    for node in nodes
    if isinstance(node, ast.Call)
    and isinstance(node.func, ast.Name)
    and node.func.id in own
]


def bound_names(nodes: list[ast.AST]) -> set[str]:
    """Return the `aiter` and `anext` a module binds itself, methods aside."""
    methods = {
        item for node in nodes if isinstance(node, ast.ClassDef)
        for item in node.body
    }
    bound: set[str] = set()
    for node in nodes:
        match node:
            case ast.FunctionDef(name=text) | ast.AsyncFunctionDef(name=text) if (
                node not in methods
            ):
                bound.add(text)
            case ast.arg(arg=text) | ast.Name(id=text, ctx=ast.Store()):
                bound.add(text)
            case ast.ImportFrom(module=module, names=names) if module != "builtins":
                bound.update(alias.asname or alias.name for alias in names)
    return bound & {"aiter", "anext"}
```

- **Tried:** yes. The three cases are refused; `anext(aiter(x))` beside a method `def anext`, an unused `def anext` and the repository's modules are written as before. The full suite, ruff, mypy and pyright pass; see Verified.
- **Behavior changes:** such modules are refused instead of written.
- **Trade-offs:** refused though the twin would work: a name bound in one scope with the builtin called in another, `aiter = aiter(source)`, and a class field so named beside `await anext(x)`. `import x as anext` and `except E as anext` are not seen.
- **Rejected:** skipping the rewrite for bound names: the builtin's calls in other scopes would then stay. Refusing every binding: it refuses modules that work today.

### Test

In `endpoint/tests/test_twin.py`: the three sources raise `ValueError` naming the line; a module with `def anext` as a method and a builtin `await anext(x)` is written.

### Verified

- Ran the script on 3.12 and 3.14: the output is as shown. With the fix all three are refused. The four trade-off shapes were run: refused with the fix, written today.
- **Lowered to low**: medium needs a caller and there is none.
- **Question rewritten** to give today's behavior, both choices and their cost. It is not answered.
- **Depends removed** and `bound_names` moved into this sketch: twin-01 no longer uses it, so a "no" here holds back nothing else.
- **Sketch corrected**: placed where it said, `found` was reset by the line after it.

## twin-04: The guide does not say the converter refuses strings, parameters and fields it would rename

- Severity: low
- Type: docs
- Where: `endpoint/docs/guides/extending.md:47-49`
- Files: `endpoint/docs/guides/extending.md`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The guide says: "Both refuse a module holding something with no blocking form, such as `asyncio.sleep` or `aclose()`, and name its line."
They also refuse some strings, parameters, keywords and fields that hold a word ending `_async` or `await `.

- **Actual:** a user learns of this from the error.
- **Expected:** the guide says it, as the module docstring of `twin.py:17-23` does.
- **Who meets it:** someone whose API has a path or field ending `_async`. They get a clear message, and only the guide is silent: low.

### Evidence

```python
from endpoint.twin import write_twin

write_twin('def go():\n    return "mode_async"\n', "aio.py")
```

```text
ValueError: aio.py:2: the twin would rename 'mode_async'
```

Python 3.14.3 and 3.12.10; the last line of the traceback.

### Cause

The sentence was not extended when the refusal was added.

### Context

- Known as U-82. From twin-01 of hunt 001.
- **Callers:** `endpoint/CHANGELOG.md:185` records the refusal; `docs/execution.md:95-99` does not mention refusals at all.
- **Same fault elsewhere:** none
- **Must keep working:** none
- **Useful:** none

### Fix

Add to the paragraph, after the sentence quoted.

```text
They also refuse a string, parameter name, keyword or annotated field holding a
word that ends `_async` (but for one such as `is_async`, which is left), and a
string holding `await `, since it may name something on the wire. Docstrings and
`__all__` are renamed.
```

- **Tried:** yes, each claim run against the converter; see Verified.
- **Behavior changes:** none.
- **Trade-offs:** none.
- **Rejected:** none.

### Test

No test: wording.

### Verified

- Ran the script on 3.12 and 3.14: refused as shown. Low is right.
- **Wording corrected.** A string is refused for a word ending `_async` anywhere in it (`"/run_async/jobs"`), not only at its end; a field only when it has a type (`mode_async = 1` in a class is renamed silently, see Unproven); `is_async` is left. Bytes are not checked (U-77, Minor), so "string" means text.

## twin-05: The converter changes `bytes`, and `async with` or `async for` in a string, without warning

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:135`, `changed_text`
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`, `endpoint/docs/guides/extending.md`
- Depends: none
- After: twin-01, twin-02, twin-04
- Question: Today the blocking copy holds different `bytes` (`b"fetch_async"` becomes `b"fetch"`) and different text (`"async with care"` becomes `"with care"`), with no warning. Refuse them, as a plain string holding `fetch_async` or `await ` already is (a), which also refuses a module where the change did no harm, such as a log message, or leave it (b)? Recommended: (a), the copy would send something else
- Note: The line of `SUFFIXED` needs wrapping under 88 columns. The guide's sentence is twin-04's.
- Verdict: confirmed

### Problem

A module of awaited operations holds `b"fetch_async"`, or a string such as `"async with care"`. The converter writes its blocking copy.

- **Actual:** both are changed in the copy, so the blocking client would send or show something else.
- **Expected:** a refusal that names the line, as for a plain string holding `fetch_async` or `await `; the docstring of `changed_text` says each may name something on the wire.
- **Who meets it:** nobody was found: no module in this workspace has either.

### Evidence

```python
from endpoint.twin import write_twin

for line in (
    'MODE = "fetch_async"',
    'BODY = b\'{"mode": "fetch_async"}\'',
    'DATA = b"await approval"',
    'NOTE = "async with care"',
):
    try: print(write_twin(line + "\n", "aio.py").splitlines()[1])
    except ValueError as exc: print("refused:", exc)
```

```text
refused: aio.py:1: the twin would rename 'fetch_async'
BODY = b'{"mode": "fetch"}'
DATA = b"approval"
NOTE = "with care"
```

Python 3.14.3 and 3.12.10, the same output.

### Cause

The rewrites work on the text of the module. `changed_text` looks for the damage only in `str` constants, and `SUFFIXED` only for `_async` and `await `.

### Context

- **Callers:** `write_twin` at `twin.py:82`
- **Same fault elsewhere:** `"__aiter__"`, `"StopAsyncIteration"` and `"anext(x)"` in a string are rewritten too (see **Trade-offs**)
- **Must keep working:** a quoted annotation such as `"AsyncBooks"` must still be rewritten; `Async` before a capital is removed everywhere, as the module's Notes say of names
- **Useful:** none

### Fix

Check `bytes` too, and add `async def`, `async with` and `async for` to `SUFFIXED`.

```python
SUFFIXED = re.compile(
    rf"\b(?!(?:{KEYWORDS})_async\b)\w+_async\b|\bawait |\basync (?=def |with |for )",
)

# changed_text, beside the `str` case
            case ast.Constant(value=bytes(raw), lineno=line) if node not in skipped:
                text = raw.decode("latin-1")
```

Name `bytes`, `async with` and `async for` in the Notes of `twin.py` and in the guide's sentence from twin-04.

- **Tried:** the code, yes: all four lines are refused, the full suite passes on 3.14, and over the 394 Python files and Markdown blocks of the package no result changed except that `tests/test_twin.py`, refused already, lists more. The wording, no
- **Behavior changes:** such a module is refused
- **Trade-offs:** `"__aiter__"`, `"StopAsyncIteration"` and `"anext(x)"` are still rewritten: such a string usually names what the blocking copy should name (`hasattr(x, "__aiter__")`)
- **Rejected:** refusing `Async` in every string, which would refuse quoted annotations

### Test

In `endpoint/tests/test_twin.py`, beside the refused strings: a `bytes` value and `"async with care"` are refused, and a quoted `"AsyncBooks"` is still renamed.

### Verified

Ran the script on 3.12 and 3.14, before and after. **Narrowed**: `Async` inside a string is documented (the Notes of `twin.py`, and hunt 001 says the same of strings), so it left the title and the problem. **Widened**: `async with` and `async for` in a string are changed the same way, from the same cause. Added the question, since the fix refuses modules written today. Low stands.

## twin-06: The converter leaves `builtins.anext(...)` in the blocking copy, which then fails when it runs

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:54`, `REWRITES`
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- After: twin-02
- Question: Today the copy is written and raises `TypeError` on the line's first run. Refuse `builtins.anext` and `builtins.aiter` (a), which also refuses a module that names one without ever calling it, or leave it (b)? `(anext)(x)` and `f = anext` pass under both. Recommended: (b), nobody writes these forms and the copy fails with a clear error
- Note: none
- Verdict: confirmed

### Problem

An awaited module calls `anext` through the `builtins` module, or passes it as a value.

- **Actual:** the copy is written, and raises `TypeError` when that line runs.
- **Expected:** a rewrite to `next`, or a refusal when the copy is written.
- **Who meets it:** nobody: plain `anext(...)` is how it is written, and that works.

### Evidence

```python
from endpoint.twin import write_twin

for body in ("anext(items)", "builtins.anext(items)", "(anext)(items)"):
    source = f"import builtins\nasync def first(items):\n    return await {body}\n"
    twin   = write_twin(source, "aio.py")
    space  = {}
    exec(twin, space)
    try: result = space["first"](iter([1]))
    except Exception as exc: result = f"{type(exc).__name__}: {exc}"
    print(twin.splitlines()[-1].strip(), "->", result)
```

```text
return next(items) -> 1
return builtins.anext(items) -> TypeError: 'list_iterator' object is not an async iterator
return (anext)(items) -> TypeError: 'list_iterator' object is not an async iterator
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

The pattern for `anext(` skips a name after a dot, so that a method of that name is left alone. Nothing checks the other forms.

### Context

- **Callers:** `write_twin`
- **Same fault elsewhere:** `aiter` the same
- **Must keep working:** `queue.anext()` and other methods of that name are not builtins
- **Useful:** none

### Fix

Refuse `builtins.anext` and `builtins.aiter` in `awaited_part`. The value form needs a record of which names the module binds, so it would stay.

```python
        case ast.Attribute(value=ast.Name(id="builtins"), attr="anext" | "aiter"):
            return node.attr
```

- **Tried:** yes: the script's second line is refused with `anext has no blocking form`, no result changes over the package's Python files and Markdown blocks, and the full suite passes (with the other fixes of this batch)
- **Behavior changes:** such a module is refused
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_twin.py`: the dotted form is refused with its line.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Tried the sketch. Completed the question with today's behavior and what each choice costs.

## twin-07: A module's own `next` or `iter` captures the call the converter writes for `anext` or `aiter`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:54`, `REWRITES`
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`, `endpoint/docs/guides/extending.md`
- Depends: none
- After: twin-02, twin-06
- Question: Today a module that binds `next` or `iter` itself and also calls the builtin `anext` or `aiter` is converted, and its blocking copy may call the module's own one. Should the converter (a) refuse a module that binds the name and calls the async builtin, which also refuses a module whose own `next` is in another scope and whose copy works today, or (b) change nothing, which leaves the wrong call silent? Recommended: (a), the same choice as twin-02, since a visible error is better than a wrong copy.
- Note: none
- Verdict: none

### Problem

An awaited module has a function or parameter called `next` or `iter`, and also calls the builtin `anext` or `aiter`. The blocking copy calls the module's own one instead of the builtin.

- **Actual:** the copy is written with no warning, and gives a wrong result or a `TypeError`.
- **Expected:** a copy that does the same, or a `ValueError` when it is written, as twin-02 gives for the opposite swap.
- **Who meets it:** an SDK author with a helper or parameter of that name. A search of `endpoint/src`, `endpoint/examples` and `scrydex/src` found none, so low.

### Evidence

```python
import asyncio, inspect
from endpoint.twin import write_twin

SOURCES = {
    "parameter": "async def go(next=None):\n    return await anext(aiter(Ones()))\n",
    "function":  "def iter(x):\n    return 'mine'\nasync def go():\n    return aiter(Ones())\n",
}
ONES = "class Ones:\n    def __aiter__(self): return self\n    async def __anext__(self): return 1\n"

def run(source):
    space = {}
    exec(source, space)
    try:
        found = space["go"]()
        return asyncio.run(found) if inspect.iscoroutine(found) else found
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"

for name, body in SOURCES.items():
    source = ONES + body
    print(name, "| awaited:", type(run(source)).__name__, "| twin:", end=" ")
    try: print(run(write_twin(source, "a.py")))
    except ValueError as exc: print("refused:", exc)
```

```text
parameter | awaited: int | twin: TypeError: 'NoneType' object is not callable
function | awaited: Ones | twin: mine
```

The same on Python 3.14 and 3.12, on the merged fixes and on the unmerged branch of twin-01 to twin-06.

### Cause

`REWRITES` turns `anext(` into `next(` and `aiter(` into `iter(` as text. Nothing asks whether the module binds the new name.

### Context

- **Callers:** `write_twin`, and the command that calls it
- **Same fault elsewhere:** the opposite swap is twin-02. The other rewrites were not examined
- **Must keep working:** a module that binds `next` and never calls `anext`
- **Useful:** `bound_names`, on the branch `endpoint-002/transports.httpx-02`

### Fix

Where the source calls the builtin `anext` or `aiter`, refuse the module if `bound_names` holds `next` or `iter`.

- **Tried:** no
- **Behavior changes:** such a module is refused
- **Trade-offs:** names count per module and not per scope, as in twin-02
- **Rejected:** none

### Test

In `endpoint/tests/test_twin.py`: both modules of the script are refused with a line.

### Verified

## Checked

- Every problem looked at here became a finding or proved wrong.
