---
id: CONTRACT-0064
title: "With `PydanticAdapter`, a type that cannot be built can let a raw Python error out"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/pydantic.py:79"
symbol: "PydanticAdapter.decode"
files:
  - "src/endpoint/adapters/pydantic.py"
  - "tests/test_adapters.py"
depends: []
after:
  - "BUG-0122"
known_as:
  - "HUNT-002/adapters.pydantic-02"
question: ""
answer: ""
note: "Failed its check twice; not merged (09a7cc9 and d1083c5 on endpoint-002/adapters.structure-01). First, a model with defer_build was still blamed on the response. Then the repair called model_rebuild on any class with an attribute of that name, which breaks a dataclass with such a field. The checker's correction, limited to BaseModel and Pydantic dataclasses, passed in a scratch copy. Errors go only in the clause around adapter_for"
commits:
  - "9c75bc1e86cde5a9c42ad3075c819110d07c08f7"
  - "20fb39f722e703e191902de360fa92e330d86b0c"
duplicate_of: ""
---

## Problem

A dataclass names something its module does not have, holds a typing mistake, or has a Pydantic hook that fails.

- **Actual:** `AttributeError`, `SyntaxError` or whatever the hook raised.
- **Expected:** `DefinitionError`, which the adapter raises for every other type it cannot build.
- **Who meets it:** someone writing a new model, on its first use.

## Evidence

```python
import json
from dataclasses import dataclass
from endpoint import PydanticAdapter, StdlibAdapter

@dataclass
class Missing:
    title: "json.Missing"  # a name the module does not have

@dataclass
class Broken:
    title: "str["          # a typing mistake

class Money:               # a type whose own hook fails
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler): return {}["amount"]

for adapter in (StdlibAdapter(), PydanticAdapter()):
    for kind in (Missing, Broken, Money):
        try: adapter.convert({"title": "Dune"}, kind); print("built")
        except Exception as exc:
            print(type(adapter).__name__, kind.__name__, "->", type(exc).__name__)
```

```text
StdlibAdapter Missing -> DefinitionError
StdlibAdapter Broken -> DefinitionError
StdlibAdapter Money -> ResponseValidationError
PydanticAdapter Missing -> AttributeError
PydanticAdapter Broken -> SyntaxError
PydanticAdapter Money -> KeyError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`adapter_for` builds a `TypeAdapter` inside the `try` that validates. That `try` names only Pydantic's own errors, and Pydantic passes these three through.

## Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** adapters.msgspec-03 is the same fault there. `StdlibAdapter` is right for the first two.
- **Must keep working:** a wrong value is still `ResponseValidationError`
- **Useful:** adapters.pydantic-01 already moves the building into a `try` of its own, which is where this belongs

Legacy HUNT-002/adapters.pydantic-02 · local/endpoint/hunts/002/findings.md:87 · local/endpoint/hunts/002/modules/adapters.pydantic.md:134

`endpoint/src/endpoint/adapters/pydantic.py:79`, `PydanticAdapter.decode`

Baseline 6d97b68b0d02. Recorded outcome blocked.

Candidate paths src/endpoint/adapters/pydantic.py, tests/test_adapters.py

## Fix

Add the errors to the clause adapters.pydantic-01 puts round `adapter_for`, in `decode` and `convert`.

```python
        try:
            adapter = self.adapter_for(target)
        except (
            PydanticUserError, PydanticUndefinedAnnotation,
            NameError, SyntaxError, *REFUSALS,
        ) as exc:
            raise unbuildable(target, exc) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

## Test

In `endpoint/tests/test_adapters.py`, the Pydantic section: the three types of the script raise `DefinitionError` from `decode` and `convert`, with the original as `__cause__`.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: removed the claim that Pydantic 2.4.2 already gives `DefinitionError` for the first type. It gives `AttributeError`, like the newest.

2026-12-24. The owner authorized a fresh repair after the two failed checks recorded above. Recheck deferred builds and unrelated model_rebuild attributes independently.

2026-12-25. A fresh Opus checker passed it on Python 3.12.10, 3.14.3, the oldest dependencies and seven Pydantic versions between. 9c75bc1 failed: it called a model's own model_rebuild. The repair, 74bec2d on the batch branch and 20fb39f here, calls BaseModel's own, and passed with models that define that name in every form, deferred and generic models, and 8 threads. Integrated baseline at f086894a4fc025ee464985b085a3e11b822cfc4c: 3729 passed, 22 skipped, 2 xfailed on 3.12.10; 3750 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
