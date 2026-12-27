---
id: CONTRACT-0081
title: "With `PydanticAdapter` or `MsgspecAdapter`, a standard `Reference[Species]` forgets what it leads to"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/generics.py:44"
symbol: "type_argument"
files:
  - "docs/guides/models.md"
  - "src/endpoint/binding/generics.py"
depends: []
after:
  - "BUG-0135"
known_as:
  - "submission/ep17/adapters/standard-reference-forgets-argument"
question: ""
answer: ""
note: "Found while checking BUG-0135. Base 52ba996 does the same. BUG-0135 at 037555d brings it to `StdlibAdapter`, for a reference behind `| None`, a list or a dict in a Pydantic dataclass, which is that fix's own regression"
commits:
  - "95ddfcff241c4bd7fc7814a79146d0ec0bc76e39"
duplicate_of: ""
---

## Problem

The models guide shows a standard generic dataclass, `Reference[Species]`, read back with `type_argument`. It works with `StdlibAdapter` only.

- **Actual:** `DefinitionError` from `type_argument` with the other two adapters. Its message names only msgspec structs and `slots=True`.
- **Expected:** `Species`, or a line in `docs/guides/models.md` and the docstring naming this limit.
- **Who meets it:** someone following the guide on a client whose `ADAPTER` is `PydanticAdapter` or `MsgspecAdapter`, with dataclass models. It fails visibly.

## Evidence

```python
from dataclasses import dataclass
from endpoint import MsgspecAdapter, PydanticAdapter, StdlibAdapter, type_argument

@dataclass
class Species:
    name: str

@dataclass
class Reference[T]:
    url: str

@dataclass
class Pokemon:
    species: Reference[Species]

for adapter in (StdlibAdapter(), PydanticAdapter(), MsgspecAdapter()):
    built = adapter.decode(b'{"species": {"url": "/1"}}', Pokemon)
    try: print(type(adapter).__name__, type_argument(built.species, Reference))
    except Exception as exc: print(type(adapter).__name__, type(exc).__name__)
```

```text
StdlibAdapter <class '__main__.Species'>
PydanticAdapter DefinitionError
MsgspecAdapter DefinitionError
```

The same at 52ba996 on 3.14, 3.12, and 3.12 with the oldest dependencies.

## Cause

`build_dataclass` in `src/endpoint/adapters/structure.py` stores `__orig_class__`. Pydantic and msgspec build the class without its argument, and store nothing.

## Context

- **Must keep working:** a Pydantic generic model keeps its argument (`test_a_pydantic_model_keeps_it`)

## Fix

Not tried. The smallest is to name the limit in the guide and the docstring.

## Test

None if only the docs change.

## Verified

Not independently verified.

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. The evidence is unchanged, as recommended: the models guide and the docstring now name the limit. Checked by the session that made the change, not by a separate checker.
