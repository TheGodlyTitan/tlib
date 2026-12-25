---
id: CONTRACT-0020
title: "The inference rule is pointed to in the wrong place and misstated"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/resolve.py:138"
symbol: "resolve_marker"
files:
  - "src/endpoint/binding/resolve.py"
  - "src/endpoint/binding/__init__.py"
depends: []
after: []
known_as:
  - "HUNT-001/binding.resolve-04"
question: ""
answer: ""
note: ""
commits:
  - "ced32d8b458c48a9285b1e165027f19b52b38402"
duplicate_of: ""
---

## Problem

`resolve_marker` says the rule is stated in "this module's docstring". `resolve.py` has no module docstring. The text it means is in the package's `__init__.py`, and that says an **unannotated** parameter is inferred. In fact any parameter without a marker is: `server_id: str` becomes a path parameter. `docs/operations.md` states it correctly.

## Evidence

`resolve.py` begins with `from __future__ import annotations`. `tests/test_core.py::test_a_name_matching_a_placeholder_becomes_a_path_parameter` passes `server_id: str`, which is annotated, and expects a path parameter.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:137-139`:

```python
    An explicit marker inside `Annotated` is returned unchanged, wherever a
    ``type`` alias or a union with `None` puts it. Anything
    else is inferred by the rule this module's docstring states.
```

`endpoint/src/endpoint/binding/__init__.py:6-14`:

```python

The rule has two halves, and the explicit half always wins:

1. A parameter annotated `Annotated[T, Query()]` -- or `Path`, `Header`,
   `Body` -- goes where its marker says.
2. An unannotated parameter whose name matches a ``{placeholder}``
   anywhere in the resolved path is a path parameter. One named ``body``
   is the body. Everything else is a query parameter.

```

## Context

- **Callers:** `resolve_marker` is used at `endpoint/src/endpoint/binding/resolve.py:95`. Found by searching for the name.

Legacy HUNT-001/binding.resolve-04 · local/endpoint/hunts/001/findings.md:188 · local/endpoint/hunts/001/modules/binding.resolve.md:225

`endpoint/src/endpoint/binding/resolve.py:138`, `endpoint/src/endpoint/binding/__init__.py:7-13`. `resolve_marker` docstring, line 138; `binding/__init__.py`, lines 7-13

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/binding.resolve.md:72, trace.md:89. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits ced32d8.

## Fix

Text only. In `resolve_marker`: "Anything else is inferred by the rule the `endpoint.binding` docstring states." In `binding/__init__.py`, rule 2: "A parameter with no marker whose name matches ...".

**Trade-offs and behavior changes:**

None: two docstrings. Checked that no test or script reads them (`tests/test_docs.py` and `tests/test_samples.py` read `docs/` and `README.md`).

## Test

None. Prose.

## Verified

confirmed -- `resolve.py` has no module docstring, and `binding/__init__.py` rule 2 says "unannotated"; text only, suite passes
