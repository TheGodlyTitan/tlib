# Module: twin

- Stage: verified
- File: endpoint/src/endpoint/twin.py

## twin-01: Strings, parameters and fields ending `_async` are silently renamed

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:44-51`, `endpoint/src/endpoint/twin.py:80`. `REWRITES` (lines 44-51), applied in `write_twin` (line 80)
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: Should `twin` refuse code that it would silently rename? Recommended: Yes.
- Note: none

### Problem

The `_async` and `await ` rules run over the whole text. A path, a `Query(alias=...)`, a string default, a parameter name or a model field ending `_async` loses the suffix, and a message holding "await " loses the word. The blocking client then sends a different request from the awaited one. `--check` cannot notice. The module's Notes warn of `async`, `await` and the `Async` prefix, not of this. An alias cannot protect the wire name, since it is renamed too. Low only because I have no named API with such a name; it is a wrong request on the wire when it happens.

### Evidence

```python
print(write_twin('''class AsyncExports(AsyncResource):
    @operation.post("/exports/generate_async")
    def create(self, run_async: Annotated[bool, Query()] = True,
               mode: Annotated[str, Query(alias="mode_async")] = "bulk_async") -> dict: ...
''', "aio.py"))
```
```
class Exports(Resource):
    @operation.post("/exports/generate")
    def create(self, run: Annotated[bool, Query()] = True,
               mode: Annotated[str, Query(alias="mode")] = "bulk") -> dict: ...
```
`'raise ValueError("please await approval")'` becomes `"please approval"`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/twin.py:43-52`:

```python
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    (r"\bAwaitable\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]", r"\1"),
    (r"\b__a(iter|enter|exit)__\b",   r"__\1__"),
)
"""Each pattern and what it becomes, applied in order.

A name such as ``is_async`` is left, since ``is`` is a keyword.
"""

```

`endpoint/src/endpoint/twin.py:79-81`:

```python
            f"{name}:{exc.lineno}: the twin is not valid Python: {exc.msg}",
        ) from exc
    left = [
```

### Context

- **Callers:** `REWRITES` is used at `endpoint/src/endpoint/twin.py:73`; `write_twin` is used at `endpoint/src/endpoint/twin.py:116`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_twin.py`, `endpoint/tests/test_pages.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

In `changed_text`, add this case before the `ast.Constant` one (tested: test_twin, test_pages, the example tests, ruff and mypy pass):
```python
case ast.keyword(arg=str(text), lineno=line):
    pass
```

**First proposal:**

Refuse, as for other things it cannot rewrite. Check the source before rewriting it.
```python
SUFFIXED = re.compile(rf"\b(?!(?:{KEYWORDS})_async\b)\w+_async\b|\bawait ")

# first line of write_twin
refuse(changed_text(source, name))
# and `refuse(left)` replaces the `if left: raise ...`

def refuse(found: list[str]) -> None:
    if found:
        raise ValueError("\n".join(found))

def changed_text(source: str, name: str) -> list[str]:
    """Return each parameter, field or string the rewrite would change.

    Each names something on the wire. A docstring and ``__all__`` do not.
    """
    try:
        nodes = list(ast.walk(ast.parse(source)))
    except SyntaxError:
        return []
    skipped: set[ast.AST] = set()
    for node in nodes:
        match node:
            case ast.Expr(value=bare):
                skipped.add(bare)
            case ast.Assign(targets=[ast.Name(id="__all__")], value=value):
                skipped.update(ast.walk(value))
    found: list[str] = []
    for node in nodes:
        match node:
            case ast.arg(arg=text, lineno=line) | ast.AnnAssign(
                target=ast.Name(id=text), lineno=line,
            ):
                pass
            case ast.Constant(value=str(text), lineno=line) if node not in skipped:
                pass
            case _:
                continue
        if SUFFIXED.search(text):
            found.append(f"{name}:{line}: the twin would rename {text!r}")
    return found
```

**Trade-offs and behavior changes:**

Sources accepted today are refused: any non-docstring string, parameter or annotated name matching the pattern, including a correct rewrite such as `getattr(self, "fetch_async")` or a log message with "await ". The author renames it or builds the string with `+`. Docstrings, `__all__`, method names, `is_async` and `"respond-async"` behave as before. The example twins and `tests/listings.py` are unaffected. Full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass.

### Test

Add the path, alias, default and parameter lines above to the refusal parametrize of `test_twin.py`.

### Verified

revised -- reproduced; fix and test pass and the example twins still match, but the fix misses a keyword argument: `dict(run_async=True)` is still renamed silently

## twin-02: Awaited-only library names pass through and the twin fails when run

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:44-51`, `endpoint/src/endpoint/twin.py:90`. `REWRITES` (lines 44-51), `awaited_part` (line 90)
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`contextlib.asynccontextmanager`, `anext`, `aiter`, `__anext__` and `StopAsyncIteration` are neither rewritten nor refused. The docstring says what cannot be rewritten is refused. The twin is written, `--check` passes, and the method fails when called. An SDK helper written with `@asynccontextmanager` (an upload or session block) meets it.

### Evidence

`exec(write_twin(src, "aio.py"), ns)` then the call; same on 3.12 and 3.14.
```python
# asynccontextmanager
'from contextlib import asynccontextmanager\n@asynccontextmanager\nasync def s():\n    yield 1\ndef go():\n    with s() as v:\n        return v\n'
# anext
'async def go():\n    return await anext(aiter([1]))\n'
# __anext__
'class C:\n    def __aiter__(self): return self\n    async def __anext__(self): raise StopAsyncIteration\nasync def go():\n    async for x in C(): pass\n    return "ok"\n'
```
```
asynccontextmanager -> TypeError '_AsyncGeneratorContextManager' object does not support the context manager protocol
anext -> TypeError 'list' object is not an async iterable
__anext__ -> TypeError iter() returned non-iterator of type 'C'
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/twin.py:43-52`:

```python
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    (r"\bAwaitable\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]", r"\1"),
    (r"\b__a(iter|enter|exit)__\b",   r"__\1__"),
)
"""Each pattern and what it becomes, applied in order.

A name such as ``is_async`` is left, since ``is`` is a keyword.
"""

```

`endpoint/src/endpoint/twin.py:89-91`:

```python

def awaited_part(node: ast.AST) -> str | None:
    """Return what one node uses that only awaited code has, or `None`."""
```

### Context

- **Callers:** `REWRITES` is used at `endpoint/src/endpoint/twin.py:73`; `awaited_part` is used at `endpoint/src/endpoint/twin.py:83`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity: `twin` is run by hand (docs/guides/extending.md) and by the examples' `--check` test; no example, doc or listing uses any of these names, the failure is loud, and a type checker on the written file reports it. Missed: `contextlib.aclosing` is left in the twin, where `with aclosing(x)` fails; refuse it in `awaited_part` (tested with the fix):
```python
case ast.alias(name="aclosing"):
    return "aclosing"
```
Trade-off: a function the module defines itself and calls `aiter(...)` or `anext(...)` has its calls renamed to the builtin, silently (`def aiter(x)` then `aiter([1])` becomes `iter([1])`), not only an imported one.

**First proposal:**

In `REWRITES`, replace the last pattern and add three:
```python
(r"\b__a(iter|next|enter|exit)__\b", r"__\1__"),
(r"(?<![.\w])(?<!def )a(iter|next)\(", r"\1("),
(r"\bStopAsyncIteration\b",      "StopIteration"),
(r"\basynccontextmanager\b",     "contextmanager"),
```

**Trade-offs and behavior changes:**

A module's own function called `aiter` or `anext`, used bare and imported rather than defined there, would be renamed at its calls. Methods (`def anext`, `self.anext()`) are unchanged. The string `"asynccontextmanager"` is rewritten. The three scripts above then return `1`, `1`, `'ok'` on both Pythons. Full `tests` folder, ruff and mypy pass.

### Test

Run the three sources above through `write_twin` and call `go()`.

The hunt named no test file. `endpoint/tests/test_twin.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14 and the three scripts pass with the fix, but it is low, misses `aclosing`, and its trade-off is wrong Severity was medium when first reported.

## twin-03: `asyncio` under another name is not refused

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:93`. `awaited_part` (line 93)
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

After `import asyncio as aio`, `await aio.sleep(1)` becomes `aio.sleep(1)`: a coroutine nobody awaits. The blocking client does not wait.

### Evidence

```
write_twin('import asyncio as aio\nasync def wait():\n    await aio.sleep(1)\n', "aio.py")  -> accepted
running it: RuntimeWarning: coroutine 'sleep' was never awaited
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/twin.py:92-94`:

```python
    match node:
        case ast.Attribute(value=ast.Name(id="asyncio"), attr=attr):
            return f"asyncio.{attr}"
```

### Context

- **Callers:** `awaited_part` is used at `endpoint/src/endpoint/twin.py:83`. Found by searching for the name.

### Fix

A case in `awaited_part`:
```python
case ast.alias(name="asyncio", asname=str()):
    return "asyncio"
```

**Trade-offs and behavior changes:**

A module importing `asyncio` under another name is refused even if it never uses it. `import asyncio` alone is still accepted. Full `tests` folder, ruff and mypy pass.

### Test

`import asyncio as aio` in the refusal parametrize.

The hunt named no test file. `endpoint/tests/test_twin.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; fix and test pass on 3.12 and 3.14

## twin-04: `typing.Awaitable[int]` becomes `typing.int`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:49`. `REWRITES`, the `Awaitable` pattern (line 49)
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A dotted `Awaitable` keeps its prefix in front of the inner type. The annotation raises when evaluated, which an operation's annotations are.

### Evidence

```
'import typing\ndef go() -> typing.Awaitable[int]: return 1\n'
twin: def go() -> typing.int: return 1
get_type_hints(go): AttributeError module 'typing' has no attribute 'int'
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/twin.py:48-50`:

```python
"""Each pattern and what it becomes, applied in order.

A name such as ``is_async`` is left, since ``is`` is a keyword.
```

### Context

- **Callers:** `REWRITES` is used at `endpoint/src/endpoint/twin.py:73`. Found by searching for the name.

### Fix

Start the pattern with the prefix: `r"\b(?:\w+\.)*Awaitable\[((?:...)+)\]"`, the rest unchanged.

**Trade-offs and behavior changes:**

None: only text that starts with a dotted `Awaitable[` changes, and a user's own `x.Awaitable[...]` was already broken by the old pattern. Full `tests` folder, ruff and mypy pass.

### Test

The line above gives `-> int`.

The hunt named no test file. `endpoint/tests/test_twin.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; fix and test pass on 3.12 and 3.14

## twin-05: A source with a byte order mark is refused as invalid Python

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/twin.py:117`. `main` (line 117)
- Files: `endpoint/src/endpoint/twin.py`, `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Python runs a UTF-8 file that starts with a BOM, which some Windows editors write. The generator refuses it.

### Evidence

```
$ printf '\xef\xbb\xbfasync def f():\n    pass\n' > bom.py; python bom.py        # runs
$ python -m endpoint.twin bom.py out.py
bom.py:1: the twin is not valid Python: invalid non-printable character U+FEFF
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/twin.py:116-118`:

```python
        expected = write_twin(
            chosen.source.read_text(encoding="utf-8"),
            chosen.source.name,
```

### Context

- **Callers:** `main` is used at `endpoint/src/endpoint/twin.py:137`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_twin.py`, `endpoint/tests/test_response_formats.py`.

### Fix

`chosen.source.read_text(encoding="utf-8-sig")`

**Trade-offs and behavior changes:**

The twin has no BOM. A `str` given to `write_twin` with a BOM is still refused. Files without one read as before. Full `tests` folder, ruff and mypy pass.

### Test

Write the source with `encoding="utf-8-sig"` and expect exit code 0.

The hunt named no test file. `endpoint/tests/test_twin.py` is where tests of this code are now.

### Verified

confirmed -- reproduced; fix and test pass on 3.12 and 3.14

## twin-06: Several rewrite and file guarantees have no test

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/twin.py:40-47`. `REWRITES`, `AWAITED_NODES`, `main`
- Files: `endpoint/tests/test_twin.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Each of these can break with every test still passing: `__aiter__` is rewritten; `Asynchronous` keeps its name; `MyAsyncThing` keeps its name; `async def` with odd spacing is refused; the source is not overwritten when named by another path; the twin is written as UTF-8.

### Evidence

Mutations 48, 49, 51, 53, 55, 58, 65 and 68 survived the full `tests` and `examples` folders. `test_a_source_is_not_written_over` builds `source.parent / "." / source.name`, and pathlib drops the `.`, so it never tests `resolve()`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 48 | 42 | `\b` dropped before `Async` | related + full | survived | twin-06 |
| 49 | 42 | capital lookahead dropped | related + full | survived | twin-06 |
| 51 | 43 | `async ` removed before anything | related + full | survived | twin-06 |
| 53 | 44 | `\b` dropped before `await` | related + full | survived | twin-06 |
| 55 | 46 | `__aiter__` not rewritten | related + full | survived | twin-06 |
| 58 | 54 | `AWAITED_NODES` only `ast.Await` | related + full | survived | twin-06 |
| 65 | 112 | same-file check without `resolve()` | related + full | survived | twin-06 |
| 68 | 124 | written without `encoding="utf-8"` | related + full | survived | twin-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/twin.py:39-48`:

```python

REWRITES: tuple[tuple[str, str], ...] = (
    (rf"\b(?!(?:{KEYWORDS})_async\b)(\w+)_async\b", r"\1"),
    (r"\bAsync(?=[A-Z])",             ""),
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    (r"\bAwaitable\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]", r"\1"),
    (r"\b__a(iter|enter|exit)__\b",   r"__\1__"),
)
"""Each pattern and what it becomes, applied in order.
```

### Context

- **Callers:** `REWRITES` is used at `endpoint/src/endpoint/twin.py:73`; `AWAITED_NODES` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

Tests only: add `__aiter__`, `Asynchronous`, `MyAsyncThing`, `xawait y` in a comment, and "the async way" in a docstring to the rewrite sample; refuse `async  def`; in the overwrite test pass the source once as a relative path (`monkeypatch.chdir`); give the sample a non-ASCII character.

**Trade-offs and behavior changes:**

None: tests only. The UTF-8 one fails only where the locale encoding is not UTF-8 (Windows before Python 3.15).

### Test

As in Fix.

The hunt named no test file. `endpoint/tests/test_twin.py` is where tests of this code are now.

### Verified

confirmed -- mutations 48, 49, 51, 53, 55, 58, 65 and 68 pass the full `tests` folder and fail tests written as the Fix describes

## Considered

- A name starting `Async` for another reason loses it, in strings too. The Notes say so.
- A module with both `fetch` and `fetch_async` gets two `fetch` definitions. ruff reports the redefinition (F811) in the written file.
- An `Awaitable[...]` wrapped over several lines is refused as "not valid Python". The message is vague but nothing wrong is written.
- A missing source or target folder ends in a traceback. It names the path, which is enough for a command-line tool.
- Comments are rewritten too. They do not run.

Every mutation tried is in `../original/modules/twin.md`.

## Minor

- none

## Unproven

- none
