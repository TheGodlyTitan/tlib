# testing.inventory
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## testing.inventory-01: Nothing checks the listed method, or that an OperationInfo goes in a set
- Verdict:   confirmed -- mutations of the listed method and of frozen=True pass the full suite; the proposed test fails on both
- Final severity: low
- Where:     `walk_operations`, lines 85-89; `OperationInfo`, `testing/operation_info.py` line 10
- Type:      test
- Severity:  low
- Problem:   `list_operations` could report every method as GET, and `OperationInfo` could stop being hashable, with the suite green. The guide says to compare the list with an API's own.
- Evidence:  Mutation 11 below and mutation 1 of testing.operation_info survive the full `tests` folder.
- Fix:       Add to `tests/test_inventory.py`. It fails for both mutants and passes on the source.

```python
def test_a_listing_names_each_method_and_goes_in_a_set():
    assert {each.method for each in set(list_operations(AsyncApi))} == {
        "GET", "DELETE",
    }
```
- Trade-off: None: a test only; ran it on the unchanged source.
- Test:      The one above.

## Elsewhere
### testing.inventory-E1: Two mounts that differ only in fixed values count as one call
- Verdict:   confirmed -- reproduced on 3.12 and 3.14: y2026.list was never called and uncalled_operations is empty; a fix now exists and passes everything
- Final severity: medium
- Correction: `Operation.call_key` is a public member, so do not add a parameter to it (tests/test_public_interface.py fails). Pair the fixed values with its key in `called` instead. In `BaseOperation.prepare` (operations/base.py, import `encode_segment` from endpoint.messages):
      ```python
      runtime.called.add((
          self.call_key(component.prefix, component.lineage),
          frozenset(
              (name, encode_segment(component.bound[name]))
              for name in component.fixed
          ),
      ))
      ```
  In `walk_operations` (testing/inventory.py) add the parameter `fixed: Mapping[str, object] | None = None`, pass `{**(fixed or {}), **value.statics}` down at each mount, and yield `(value.call_key(prefix, lineage), values)` (the same for `other`), where `values = frozenset((k, encode_segment(v)) for k, v in (fixed or {}).items())`. The plan cache is unchanged. One new edge, not tested: a mount fixing an unwritable value (`""`) would now make `list_operations` raise. Test:
      ```python
      api = Api(transport=MockTransport([Route.json("GET", "/2025/members", {})]))  # Api as in Evidence
      api.y2025.list()
      assert [each.name for each in uncalled_operations(api)] == ["y2026.list"]
      ```
- Owner: testing.inventory-E1 (changes operations.base and testing.inventory)
- Module:    operations.base (`BaseOperation.call_key`, and `prepare` where it adds to `runtime.called`)
- Severity:  medium
- Problem:   The key is the operation, the mount path template and the component classes. Values a mount fixes are not in it. So one class mounted twice at `/{year}/members` with `year=2025` and `year=2026` is one key. Calling one marks both as called, and `uncalled_operations` reports full coverage although one mount never ran. Its docstring says "Each mount of a component counts apart". `list_operations` lists both names.
- Evidence:  3.12 and 3.14.
```python
class Members(Namespace[dict]):
    @operation("GET", "/")
    def list(self) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    @namespace(path="/{year}/members", year=2025)
    def y2025(self) -> Members: ...
    @namespace(path="/{year}/members", year=2026)
    def y2026(self) -> Members: ...

api = Api(transport=MockTransport([Route.json("GET", "/2025/members", {})]))
api.y2025.list()
print(uncalled_operations(api))     # [] ; expected y2026.list
```
No fix was tried.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 34 | `kind = client if isinstance(client, type) else type(client)` to `kind = type(client)` | related | caught |  |
| 2 | 66 | `for each in (client, *others) for key` to `for each in (client,) for key` | related | caught |  |
| 3 | 70 | `if key not in called` to `if key in called` | related | caught |  |
| 4 | 86 | `name = f"{name}{attribute}",` to `name = attribute,` | related | caught |  |
| 5 | 90 | `for form in value.formats:` to `for form in ():` | related, then full `tests` | caught |  |
| 6 | 93 | `name = f"{name}{attribute}.using({form.accept})",` to `name = f"{name}{attribute}",` | related, then full `tests` | caught |  |
| 7 | 100 | `continue yield from` to `pass yield from` | related | caught |  |
| 8 | 104 | `(*lineage, child),` to `(child,),` | related | caught |  |
| 9 | 103 | `prefix.join(value.template()),` to `prefix,` | related | caught |  |
| 10 | 85 | `value.call_key(prefix, lineage), OperationInfo(` to `value.call_key(prefix, ()), OperationInfo(` | related | caught |  |
| 11 | 87 | `method = value.method, path = path, ) for` to `method = "GET", path = path, ) for` | related, then full `tests` | survived | testing.inventory-01 |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- A component mounted beneath itself is listed once: the docstring says so.
- Each format is listed and counted apart, as the guide says.

## Unproven
None.
