# Phase 2 — fold `PAGE_SIZE` into `core/resource.py`

**Thread 1, second of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Phase 1 lands first.

Proposal: §8 "Phase 2", §6 move 1 and deletion 2. Findings F11, F13, F14.

## Files you may touch

- `src/scrydex/core/resource.py`
- `src/scrydex/core/collection.py` — delete
- `src/scrydex/core/__init__.py`
- `src/scrydex/pokemon/listings.py`

Nothing else.

## The change

`core/collection.py` is fifteen lines holding one constant. Rule 7: a module
that small is a section of the module that uses it.

1. **Move the constant into `core/resource.py`.** `PAGE_SIZE = 100` and its
   docstring (`collection.py:14-15`) go beside `LOG` at `resource.py:46`.

2. **Carry the corrected docstring with it.** `collection.py:1-5` is F14's
   fifth stale docstring: it names `BaseResource.sweep` where the walk is
   `_sweep`. Phase 0 deliberately left it — editing a docstring in a file this
   phase deletes is a no-op diff. Fold the corrected sentence into
   `resource.py`'s docstring or into `PAGE_SIZE`'s, naming `_sweep`. Invoke
   **`docstring-writing`**.

3. **Add `"PAGE_SIZE"` to `core/resource.py`'s `__all__`** at `:38-43`. This is
   the trap: `core/__init__.py:24` already lists `"PAGE_SIZE"` in the package
   `__all__`, and `from .resource import *` honours the module's `__all__`, so
   omitting it unbinds the name and
   `test_surface.py::test_every_exported_name_is_bound` goes red.

4. **Drop `from .collection import *`** at `core/__init__.py:11`. Leave
   `core/__init__.py`'s `__all__` alone — `"PAGE_SIZE"` stays at `:24`, now
   satisfied by `resource.py`.

5. `git rm src/scrydex/core/collection.py`.

6. **Drop pokemon's duplicate.** `pokemon/listings.py:40-42` defines a second
   `PAGE_SIZE = 100` with its own docstring; `:143` reads it. Delete the
   definition and widen the existing import at `:24`:

   ```python
   from scrydex.core import BaseResource, PAGE_SIZE
   ```

   Invoke **`import-organizing`** for that line.

## Check

```sh
.venv/Scripts/python.exe -c "from scrydex.core import PAGE_SIZE"
.venv/Scripts/python.exe -m pytest tests/unit/core tests/unit/pokemon -q
grep -rn "PAGE_SIZE = " src
```

The grep must return exactly **one** line (was 2).

Then the full gate from the preamble.

## When it lands

1. Commit phase 2, `progress.md` in the same commit.
2. End of thread 1. Update **`prompts/phase-3.md`** and
   **`prompts/phase-9.md`** per the handoff protocol — in particular, if you
   shifted any line in `core/` or `pokemon/`, re-grep the citations those two
   prompts make.
