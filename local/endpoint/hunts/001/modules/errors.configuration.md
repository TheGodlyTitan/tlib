# Module: errors.configuration

- Stage: verified
- File: endpoint/src/endpoint/errors/configuration.py

## errors.configuration-01: `DefinitionError` docstring leaves out the `bind` errors

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/errors/configuration.py:12-19`. `DefinitionError`, lines 12-19
- Files: `endpoint/src/endpoint/errors/configuration.py`, `endpoint/docs/reference.md`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says the error means a malformed declaration, raised while a class is defined or on the first call that reaches a broken declaration. `Component.bind` (components/base.py:133-145) also raises it when the declaration is sound and the caller passes a wrong argument. An SDK user who reads the class docstring would not expect `bind(typo=1)` to raise it, or know that `except DefinitionError` catches a caller's mistake.

### Evidence

Script, run with Python 3.12 and 3.14 against the snapshot:
```python
from endpoint import *

class Bills(Namespace[dict]):
    @operation.get("/{kind}")
    def get(self, kind: str) -> dict: ...

class Api(Client):
    HOST = "https://x.test"
    @namespace(path="/bill/{congress}", congress=119)
    def bills(self) -> Bills: ...

for name, call in [("bind unknown", lambda: Api().bills.bind(nope=1)),
                   ("bind fixed", lambda: Api().bills.bind(congress=1)),
                   ("bound= unknown", lambda: Api(bound={"nope": 1}))]:
    try:
        call()
    except EndpointError as e:
        print(name, "->", type(e).__name__, e)
```
Output (both versions):
```
bind unknown -> DefinitionError Bills has no path parameter(s) nope; it declares: congress, kind
bind fixed -> DefinitionError Bills.congress is fixed to 119 by its mount and cannot be bound to 1
bound= unknown -> ConfigurationError bound= names nope, which no path of Api has; it declares: congress, kind
```
The behaviour itself is deliberate: `bind`'s docstring, docs/guides/components.md:86 and tests/test_binding.py and test_client.py:251 all say `DefinitionError`. Only the class docstring is behind.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/configuration.py:11-20`:

```python

class DefinitionError(EndpointError):
    """An API declaration is malformed.

    Raised while a `Client`, `Namespace` or `Resource` subclass is being
    defined, or on the first call that reaches a broken declaration. A
    malformed path template, a `@resource` mounted on a `Client`, or an
    annotation that cannot be resolved all land here.
    """

```

### Context

- **Callers:** `DefinitionError` is used at `endpoint/src/endpoint/adapters/fields.py:65`, `endpoint/src/endpoint/adapters/registry.py:78`, `endpoint/src/endpoint/adapters/registry.py:100`, `endpoint/src/endpoint/binding/declaration.py:73`, `endpoint/src/endpoint/binding/generics.py:70`, `endpoint/src/endpoint/binding/generics.py:86`, `endpoint/src/endpoint/binding/generics.py:93`, `endpoint/src/endpoint/binding/hints.py:89` and 36 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_binding.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_generics.py`.

### Fix

Add one sentence to the docstring. The summary line stays, so docs/reference.md does not change.
```python
    annotation that cannot be resolved all land here. So does a `bind` that
    names a parameter no path declares, or changes one its mount fixed.
```

**Trade-offs and behavior changes:**

None. Docstring only. Tried in a copy: test_public_interface, test_docs, test_binding, test_client and test_layers gave 306 passed; ruff passed.

### Test

None useful. It is prose.

### Verified

confirmed -- both `bind` errors reproduced on 3.12 and 3.14, and `Component.bind` documents them; only text changes

## Considered

- `bind` raises `DefinitionError` while `bound=` in the constructor raises `ConfigurationError` for the same unknown name. The split is documented on each, tested, and follows where the value is given: client settings are configuration. Changing either class would break callers who catch it.
- The `ConfigurationError` docstring lists four causes, and there are more (a missing optional library, an empty token, an unmounted component, an unmatched mock route). The list reads as examples and the summary line covers them.
- Two docstring-only classes share one module, against "one class per module". The owner decided errors stay grouped by what failed.

Every mutation tried is in `../original/modules/errors.configuration.md`.

## Minor

- none

## Unproven

- none
