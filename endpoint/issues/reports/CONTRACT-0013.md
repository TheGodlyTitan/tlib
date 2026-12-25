---
id: CONTRACT-0013
title: "A type Pydantic cannot build raises a raw Pydantic error"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/pydantic.py:67-79"
symbol: "decode"
files:
  - "src/endpoint/adapters/pydantic.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.pydantic-03"
question: ""
answer: ""
note: ""
commits:
  - "a37931e20b83646c3c35361edf28dfeef3f35617"
duplicate_of: ""
---

## Problem

A plain class, a msgspec struct or an unresolved forward reference as the response type raises `pydantic.errors.*` after the request was sent. `except EndpointError` misses it. `StdlibAdapter` turns the same mistakes into Endpoint errors and names the right adapter.

## Evidence

On 3.14 and 3.12:

    PydanticAdapter().decode(b'{}', Plain)         # PydanticSchemaGenerationError
    PydanticAdapter().decode(b'{"id":1}', Coin)    # msgspec struct: the same
    PydanticAdapter().decode(b'{}', list["Nope"])  # PydanticUserError; on 2.4.2 PydanticUndefinedAnnotation

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/pydantic.py:66-80`:

```python

        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                for error in exc.errors()
            ):
                raise ResponseDecodingError(
                    f"response body is not valid JSON: {exc}",
                ) from exc
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
```

`endpoint/src/endpoint/adapters/pydantic.py:85-92`:

```python

        try:
            return self.adapter_for(target).validate_python(value)
        except ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

```

## Context

- **Callers:** `PydanticAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as adapters.msgspec-E2, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`, `endpoint/tests/test_references.py`.

**adapters.msgspec-E2, seen from `adapters.msgspec`: `PydanticAdapter` lets `PydanticSchemaGenerationError` escape**

For a type Pydantic cannot build, `decode` and `convert` raise Pydantic's own error, so `except EndpointError` misses it. `StdlibAdapter` raises `DefinitionError`.

Verdict: confirmed -- covered by adapters.pydantic-03 (`PydanticSchemaGenerationError` is a `PydanticUserError`)

With `class C: pass`, `PydanticAdapter().decode(b'{}', C)` and `.convert({}, C)` both raise `pydantic.errors.PydanticSchemaGenerationError`.

Legacy HUNT-001/adapters.pydantic-03 · local/endpoint/hunts/001/findings.md:150 · local/endpoint/hunts/001/modules/adapters.pydantic.md:231

`endpoint/src/endpoint/adapters/pydantic.py:67-79`, `endpoint/src/endpoint/adapters/pydantic.py:86-91`. `decode` lines 67-79 and `convert` lines 86-91

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.pydantic.md:104, trace.md:47. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits a37931e.

## Fix

In both `decode` and `convert`, import `PydanticUserError` and `PydanticUndefinedAnnotation` from `pydantic`, import `DefinitionError`, and add before `except ValidationError`:

    except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
        raise DefinitionError(
            f"PydanticAdapter cannot build {target!r}: {exc}",
        ) from exc

`PydanticUndefinedAnnotation` is not a subclass of `PydanticUserError`, so both are needed.

**Trade-offs and behavior changes:**

Code that catches the Pydantic class directly would stop matching; it stays as `__cause__`. A `PydanticUserError` raised inside a user's validator is renamed too. Good inputs are unaffected: only `except` clauses are added. Full `tests`: 1603 passed, 1 skipped; ruff, mypy and pyright clean.

## Test

@pytest.mark.parametrize("target", [Plain, list["Nope"]])
    def test_an_unbuildable_type_is_a_definition_error(target):
        with pytest.raises(DefinitionError):
            PydanticAdapter().decode(b"{}", target)
        with pytest.raises(DefinitionError):
            PydanticAdapter().convert({}, target)

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- all three raise raw on 3.12 and 3.14; the fix and test pass, also on pydantic 2.4.2; covers adapters.msgspec-E2 (this fault)
