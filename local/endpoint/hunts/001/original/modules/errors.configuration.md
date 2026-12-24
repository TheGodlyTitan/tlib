# errors.configuration
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## errors.configuration-01: `DefinitionError` docstring leaves out the `bind` errors
- Verdict:   confirmed -- both `bind` errors reproduced on 3.12 and 3.14, and `Component.bind` documents them; only text changes
- Final severity: low
- Where:     `DefinitionError`, lines 12-19
- Type:      contract
- Severity:  low
- Problem:   The docstring says the error means a malformed declaration, raised while a class is defined or on the first call that reaches a broken declaration. `Component.bind` (components/base.py:133-145) also raises it when the declaration is sound and the caller passes a wrong argument. An SDK user who reads the class docstring would not expect `bind(typo=1)` to raise it, or know that `except DefinitionError` catches a caller's mistake.
- Evidence:  Script, run with Python 3.12 and 3.14 against the snapshot:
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
- Fix:       Add one sentence to the docstring. The summary line stays, so docs/reference.md does not change.
  ```python
      annotation that cannot be resolved all land here. So does a `bind` that
      names a parameter no path declares, or changes one its mount fixed.
  ```
- Trade-off: None. Docstring only. Tried in a copy: test_public_interface, test_docs, test_binding, test_client and test_layers gave 306 passed; ruff passed.
- Test:      None useful. It is prose.

## Elsewhere
### errors.configuration-E1: One fault, an adapter with no `convert()`, raises two different classes
- Verdict:   confirmed -- reproduced on 3.12 and 3.14, with one request sent in both cases; already covered
- Final severity: low
- Owner: adapters.registry-01
- Module:    adapters.registry
- Severity:  low
- Problem:   An adapter without `convert()` given as `adapter=` raises `ConfigurationError` (engine/responses.py:150-154). The same adapter registered in an `AdapterRegistry` raises `DefinitionError` (adapters/registry.py:99-103). In both cases the request has already been sent. `DefinitionError` is documented as a malformed API declaration and `ConfigurationError` as a setting that cannot serve a request. A caller who catches `ConfigurationError` misses the registry case. tests/test_adapters.py:229 and tests/test_formats.py:346 each pin one of the two; I found no comment or doc giving a reason for the difference.
- Evidence:  Script, same output on Python 3.12 and 3.14:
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

## Mutations
Unmutated copy first: full `tests` folder, 1603 passed, 1 skipped. Each row ran the full `tests` folder on Python 3.14.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 12 | `DefinitionError` base is `Exception` | tests | caught (test_public_interface) | |
| 2 | 22 | `ConfigurationError` base is `Exception` | tests | caught (test_public_interface) | |
| 3 | 12 | `DefinitionError` also derives from `ValueError` | tests | caught (test_public_interface) | |
| 4 | 22 | `ConfigurationError` subclasses `DefinitionError` | tests | caught (test_public_interface) | |
| 5 | end | `DefinitionError = ConfigurationError` | tests | survived | Does not matter: a contrived edit that no ordinary change would make. It would take a test that the two classes are distinct. |
| 6 | end | `ConfigurationError = DefinitionError` | tests | survived | Same as 5. |
| 7 | 7 | Drop `"ConfigurationError"` from this module's `__all__` | tests | survived | Does not matter: errors/__init__.py imports both names explicitly, so nothing reads this `__all__` to export them. |

## Considered and kept
- `bind` raises `DefinitionError` while `bound=` in the constructor raises `ConfigurationError` for the same unknown name. The split is documented on each, tested, and follows where the value is given: client settings are configuration. Changing either class would break callers who catch it.
- The `ConfigurationError` docstring lists four causes, and there are more (a missing optional library, an empty token, an unmounted component, an unmatched mock route). The list reads as examples and the summary line covers them.
- Two docstring-only classes share one module, against "one class per module". The owner decided errors stay grouped by what failed.

## Unproven
None.
