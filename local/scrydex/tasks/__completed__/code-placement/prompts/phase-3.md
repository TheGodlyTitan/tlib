# Phase 3 — reverse the `api/ → account/` edge

**Thread 2, first of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Then phase 9 in the same thread.

Proposal: §8 "Phase 3", §6 move 2, §10 Q8 (answered: reverse it). Finding F4.

## Why

`api/` is the transport layer and `account/` is a namespace above it, so
`api/http.py:27` importing from `scrydex.account` is the one edge in the
package that runs against the direction rule. `USAGE_PATH` is a path string —
it belongs in the transport layer, not in the namespace that happens to call
it.

## Files you may touch

- `src/scrydex/api/utils.py`
- `src/scrydex/api/__init__.py`
- `src/scrydex/api/http.py`
- `src/scrydex/account/namespace.py`
- `src/scrydex/account/__init__.py`

Nothing else.

## The change

1. **Move the constant.** `account/namespace.py:26-28`:

   ```python
   USAGE_PATH = "/account/v1/usage"
   """The path of the account usage endpoint, which the credit cap does
   not block."""
   ```

   goes into `src/scrydex/api/utils.py` beside the other module constants
   (`BACKOFF_BASE` is at `:29`). Add `"USAGE_PATH"` to that module's `__all__`
   at `:22-26`.

2. **Re-export from the facade.** Add `"USAGE_PATH"` to `api/__init__.py`'s
   `__all__` at `:7-14`; `from .utils import *` at `:4` already carries it.

3. **Rewrite, do not delete, `api/http.py:27`.** It currently reads
   `from scrydex.account import USAGE_PATH`; it becomes
   `from .utils import USAGE_PATH`. **`api/http.py:142` reads the name** —
   deleting the import breaks the credit-cap exemption. The module already has
   a `from .utils import (...)` block at `:30`; fold it in there rather than
   adding a second statement. Invoke **`import-organizing`**.

4. **`account/namespace.py`:** drop the constant, drop `"USAGE_PATH"` from the
   `__all__` at `:20-23`, and import it: `from scrydex.api import USAGE_PATH`.
   `:68` (`raise LocalOnlyError(USAGE_PATH)`) and `:70`
   (`self._client._http.get(USAGE_PATH)`) keep working unchanged.

5. **Two comments name the old direction and must be corrected** — invoke
   **`docstring-writing`**:
   - `account/namespace.py:5-6`: "`api/http.py` reads `USAGE_PATH` from here to
     exempt the endpoint from the credit-cap latch" — now the reverse.
   - `account/__init__.py:11-13`: the facade comment says "`AccountNamespace`
     and `USAGE_PATH` are bound and unadvertised … the path is read by
     `api/http.py` rather than by a caller". `USAGE_PATH` is no longer bound
     here at all; the comment keeps only the `AccountNamespace` half.

## Check

```sh
.venv/Scripts/python.exe -c "from scrydex.api import USAGE_PATH"
.venv/Scripts/python.exe -m pytest tests/unit/api tests/unit/account -q
```

Then the graph — no `scrydex.api.* -> scrydex.account` edge may remain:

```sh
P=.local/branches/code-placement/scripts
F="pokemon lorcana mtg gundam one_piece riftbound"
S="models lib config query utils errors core api storage account events images vision"
.venv/Scripts/python.exe $P/import_graph.py --src src --root scrydex --features $F --shared $S --json
```

Check `importers["scrydex.account"]` for any remaining `scrydex.api` callers. The graph still exits 1 for the four game imports in `vision/types.py` and lists `scrydex.vision` itself as an orphan. <!-- added by phase 1 -->

Then the full gate from the preamble.

## When it lands

1. Commit phase 3, `progress.md` in the same commit.
2. Then run phase 9 in this thread.
3. At the end of the thread, update **`prompts/phase-4.md`** per the handoff
   protocol.
