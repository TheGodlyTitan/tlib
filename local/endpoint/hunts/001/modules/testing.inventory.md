# Module: testing.inventory

- Stage: verified
- File: endpoint/src/endpoint/testing/inventory.py

## testing.inventory-01: Nothing checks the listed method, or that an OperationInfo goes in a set

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/testing/inventory.py:85-89`, `endpoint/src/endpoint/testing/operation_info.py:10`. `walk_operations`, lines 85-89; `OperationInfo`, `testing/operation_info.py` line 10
- Files: `endpoint/tests/test_inventory.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`list_operations` could report every method as GET, and `OperationInfo` could stop being hashable, with the suite green. The guide says to compare the list with an API's own.

### Evidence

Mutation 11 below and mutation 1 of testing.operation_info survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 34 | `kind = client if isinstance(client, type) else type(client)` to `kind = type(client)` | related | caught |  |
| 11 | 87 | `method = value.method, path = path, ) for` to `method = "GET", path = path, ) for` | related, then full `tests` | survived | testing.inventory-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/testing/inventory.py:84-90`:

```python
            path = prefix.join(value.declared).template
            yield value.call_key(prefix, lineage), OperationInfo(
                name   = f"{name}{attribute}",
                method = value.method,
                path   = path,
            )
            for form in value.formats:
```

`endpoint/src/endpoint/testing/operation_info.py:9-11`:

```python

@dataclass(frozen=True, slots=True)
class OperationInfo:
```

### Context

- **Callers:** `walk_operations` is used at `endpoint/src/endpoint/testing/inventory.py:35`, `endpoint/src/endpoint/testing/inventory.py:69`, `endpoint/src/endpoint/testing/inventory.py:101`; `OperationInfo` is used at `endpoint/src/endpoint/testing/inventory.py:28`, `endpoint/src/endpoint/testing/inventory.py:41`, `endpoint/src/endpoint/testing/inventory.py:79`, `endpoint/src/endpoint/testing/inventory.py:85`, `endpoint/src/endpoint/testing/inventory.py:92`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_inventory.py`.

### Fix

Add to `tests/test_inventory.py`. It fails for both mutants and passes on the source.

```python
def test_a_listing_names_each_method_and_goes_in_a_set():
    assert {each.method for each in set(list_operations(AsyncApi))} == {
        "GET", "DELETE",
    }
```

**Trade-offs and behavior changes:**

None: a test only; ran it on the unchanged source.

### Test

The one above.

### Verified

confirmed -- mutations of the listed method and of frozen=True pass the full suite; the proposed test fails on both

## Considered

- A component mounted beneath itself is listed once: the docstring says so.
- Each format is listed and counted apart, as the guide says.

Every mutation tried is in `../original/modules/testing.inventory.md`.

## Minor

- none

## Unproven

- none
