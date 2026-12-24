# binding.plan
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/plan.py`.

## binding.plan-01: Nothing tests that only a path argument is left to a bound value
- Verdict:   confirmed -- mutations 53 and 55 pass the full `tests` folder and fail the test
- Final severity: low
- Where:     `BindingPlan.arguments`, line 107
- Type:      test
- Severity:  low
- Problem:   Two rules on one line have no test. (1) Only a PATH spec may be skipped for a bound name. Without that check, a required query or header argument whose wire name equals a bound name is dropped with no error. (2) The bound name is the wire name, not the Python name. With `spec.name`, `Path(alias=...)` plus `.bind()` reports a missing argument.
- Evidence:  Mutations 53 and 55 survived the full `tests` folder. The test below passes on the unchanged source and fails under both.
- Fix:       Add the test.
- Trade-off: None: test only. Checked that it passes on 3.12 and 3.14.
- Test:      In `tests/test_core.py`:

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

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 48 | 50 | `ordered = [*self.path, *self.query, *self.headers]` to `ordered = [*self.query, *self.path, *self.headers]` | related, then `tests` | survived | Equivalent: readers filter by location, and `missing` is sorted. |
| 49 | 81 | `> len(self.positional)` to `>= len(self.positional)` | related | caught | - |
| 50 | 90 | `if name not in self.accepted:` to `if False:` | related | caught | - |
| 51 | 91 | `or "none"` to `or ""` | related, then `tests` | survived | Message wording for an operation with no arguments. |
| 52 | 96 | `if name in values:` to `if False:` | related | caught | - |
| 53 | 107 | `spec.location is Location.PATH and` to (removed) | related, then `tests` | survived | binding.plan-01 |
| 54 | 107 | `if spec.location is Location.PATH and spec.wire in bound:` to `if False:` | related | caught | - |
| 55 | 107 | `spec.wire in bound` to `spec.name in bound` | related, then `tests` | survived | binding.plan-01 |
| 56 | 112 | `values[spec.name] = spec.default` to `pass` | related | caught | - |
| 57 | 115 | `sorted(missing)` to `missing` | related, then `tests` | survived | Order of names in an error message. |

## Considered and kept
- `specs` builds a new tuple on every access, twice per call. Measured on 3.14: 0.2 µs each, `arguments` 1.3 µs.
- A positional-only parameter may be passed by keyword, unlike in Python. Type checkers already refuse such a call, and nothing is sent wrongly.
- A default is returned as the declared object, not a copy. Nothing in the request path changes a value in place.

## Unproven
None.
