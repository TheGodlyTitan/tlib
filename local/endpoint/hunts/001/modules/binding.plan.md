# Module: binding.plan

- Stage: verified
- File: endpoint/src/endpoint/binding/plan.py

## binding.plan-01: Nothing tests that only a path argument is left to a bound value

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/binding/plan.py:107`. `BindingPlan.arguments`, line 107
- Files: `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Two rules on one line have no test. (1) Only a PATH spec may be skipped for a bound name. Without that check, a required query or header argument whose wire name equals a bound name is dropped with no error. (2) The bound name is the wire name, not the Python name. With `spec.name`, `Path(alias=...)` plus `.bind()` reports a missing argument.

### Evidence

Mutations 53 and 55 survived the full `tests` folder. The test below passes on the unchanged source and fails under both.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/plan.py`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 53 | 107 | `spec.location is Location.PATH and` to (removed) | related, then `tests` | survived | binding.plan-01 |
| 55 | 107 | `spec.wire in bound` to `spec.name in bound` | related, then `tests` | survived | binding.plan-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/binding/plan.py:106-108`:

```python
                continue
            if spec.location is Location.PATH and spec.wire in bound:
                continue
```

### Context

- **Callers:** `BindingPlan` is used at `endpoint/src/endpoint/binding/resolve.py:49`, `endpoint/src/endpoint/binding/resolve.py:117`, `endpoint/src/endpoint/operations/plan.py:44`. Found by searching for the name.

### Fix

Add the test.

**Trade-offs and behavior changes:**

None: test only. Checked that it passes on 3.12 and 3.14.

### Test

In `tests/test_core.py`:

      def test_only_a_path_argument_is_left_to_a_bound_value():
          def op(
              self,
              region: Annotated[str, Query()],
              key:    Annotated[str, Path("id")],
          ) -> None: ...

          plan = plan_for(op, "/{id}")
          assert plan.arguments((), {"region": "eu"}, {"id": "1"}) == {"region": "eu"}
          with pytest.raises(RequestValidationError, match="region"):
              plan.arguments((), {}, {"id": "1", "region": "us"})

### Verified

confirmed -- mutations 53 and 55 pass the full `tests` folder and fail the test

## Considered

- `specs` builds a new tuple on every access, twice per call. Measured on 3.14: 0.2 µs each, `arguments` 1.3 µs.
- A positional-only parameter may be passed by keyword, unlike in Python. Type checkers already refuse such a call, and nothing is sent wrongly.
- A default is returned as the declared object, not a copy. Nothing in the request path changes a value in place.

Every mutation tried is in `../original/modules/binding.plan.md`.

## Minor

- none

## Unproven

- none
