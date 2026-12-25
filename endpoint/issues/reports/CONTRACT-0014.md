---
id: CONTRACT-0014
title: "An adapter with no `convert()` raises the wrong error class in the registry"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/registry.py:99-103"
symbol: "AdapterRegistry.convert"
files:
  - "src/endpoint/adapters/registry.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.registry-01"
question: "Raise `ConfigurationError` for an adapter with no `convert`, as the engine does? Recommended: Yes. One existing test changes."
answer: "recommended"
note: ""
commits:
  - "8cdf14690b2abf671095a6c6ae96ba7c13ca9cdf"
duplicate_of: ""
---

## Problem

From errors.configuration-E1 (this fault). The same fault raises two classes. A JSON-only adapter given as `adapter=` raises `ConfigurationError` (`engine/responses.py` 150-154). Registered in a registry, it raises `DefinitionError`, which `docs/guides/errors.md` defines as "A declaration is wrong". The declaration is fine here; the client's adapter cannot serve it. A caller who catches `ConfigurationError` misses the registry case. The history gives no reason for the difference.

## Evidence

Same output on Python 3.12 and 3.14:

    from endpoint import AdapterRegistry, Client
    from endpoint.messages import Response
    from endpoint.testing import MockTransport
    class JsonOnly:
        def decode(self, content, target): return 1
        def encode(self, value): return b"1"
    def csv(adapter):
        wire = MockTransport(fallback=lambda q: Response(200, {"content-type": "text/csv"}, b"a\n1\n"))
        try: Client(host="https://x.test", transport=wire, adapter=adapter).request("GET", "/x", complex)
        except Exception as e: print(type(e).__name__, "-", e)
    reg = AdapterRegistry(); reg.register(lambda kind: True, JsonOnly())
    csv(JsonOnly()); csv(reg)

    ConfigurationError - JsonOnly has no convert(), so it cannot build a model from a text/csv body
    DefinitionError - JsonOnly has no convert(), so it cannot build <class 'complex'> from a body that is not JSON

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/registry.py:98-104`:

```python
        adapter = self.adapter_for(target)
        if not isinstance(adapter, ModelConverter):
            raise DefinitionError(
                f"{type(adapter).__name__} has no convert(), so it cannot "
                f"build {target!r} from a body that is not JSON",
            )
        return adapter.convert(value, target)
```

## Context

- **Callers:** `AdapterRegistry` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.configuration-E1, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_generics.py`.

**errors.configuration-E1, seen from `errors.configuration`: One fault, an adapter with no `convert()`, raises two different classes**

An adapter without `convert()` given as `adapter=` raises `ConfigurationError` (engine/responses.py:150-154). The same adapter registered in an `AdapterRegistry` raises `DefinitionError` (adapters/registry.py:99-103). In both cases the request has already been sent. `DefinitionError` is documented as a malformed API declaration and `ConfigurationError` as a setting that cannot serve a request. A caller who catches `ConfigurationError` misses the registry case. tests/test_adapters.py:229 and tests/test_formats.py:346 each pin one of the two; I found no comment or doc giving a reason for the difference.

Verdict: confirmed -- reproduced on 3.12 and 3.14, with one request sent in both cases; already covered

Script, same output on Python 3.12 and 3.14:
```python
from endpoint import *
from endpoint.testing import MockTransport

class JsonOnly:
    def decode(self, content, target): ...
    def encode(self, value): ...

def run(adapter):
    wire = MockTransport(fallback=lambda r: Response(200, {"content-type": "text/csv"}, b"a\n1\n"))
    try:
        Client(host="https://x.test", transport=wire, adapter=adapter).request("GET", "/x", complex)
    except EndpointError as e:
        print(type(e).__name__, "-", e, "| requests sent:", len(wire.calls))

run(JsonOnly())
registry = AdapterRegistry()
registry.register(lambda kind: True, JsonOnly())
run(registry)
```
Output:
```
ConfigurationError - JsonOnly has no convert(), so it cannot build a model from a text/csv body | requests sent: 1
DefinitionError - JsonOnly has no convert(), so it cannot build <class 'complex'> from a body that is not JSON | requests sent: 1
```
Likely fix: `AdapterRegistry.convert` raises `ConfigurationError`, and test_adapters.py:229 expects it. Not tried. It changes which class a caller catches, so it is a small behaviour change.

Legacy HUNT-001/adapters.registry-01 · local/endpoint/hunts/001/findings.md:156 · local/endpoint/hunts/001/modules/adapters.registry.md:6

`endpoint/src/endpoint/adapters/registry.py:99-103`. `AdapterRegistry.convert`, lines 99-103

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.registry.md:5, trace.md:53. Raised low, verdict confirmed, first check passed, changes src+test, side effect U-69. Converted scope is historical. Legacy commits 8cdf146.

## Fix

Raise `ConfigurationError`, and expect it in `tests/test_adapters.py` line 229 (that file already imports it).

    from endpoint.errors import (
        ConfigurationError,
        DefinitionError,
    )
    ...
        raise ConfigurationError(
            f"{type(adapter).__name__} has no convert(), so it cannot "
            f"build {target!r} from a body that is not JSON",
        )

Tested alone: full `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), ruff, mypy and pyright pass.

**Trade-offs and behavior changes:**

Code that catches `DefinitionError` for this case stops catching it. Both classes derive from `EndpointError`. The message is unchanged. Compared mixed, empty, bytes, `None`, set, tuple and dataclass bodies and a mixed decode: only this error's class differs.

## Test

`tests/test_adapters.py::test_a_registered_adapter_serves_only_the_types_it_matches` with `pytest.raises(ConfigurationError, ...)`. It fails on the current code.

## Verified

confirmed -- both classes reproduced; the fix passes with the changed test

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. A bare and a registered adapter both raise `ConfigurationError` in both clients. Restoring the old class failed 1 test. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
