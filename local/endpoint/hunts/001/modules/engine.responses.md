# Module: engine.responses

- Stage: verified
- File: endpoint/src/endpoint/engine/responses.py

## engine.responses-01: No test covers an optional `type` alias, `Optional` on 3.12, or a `null` body for a model that allows it

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/responses.py:54`, `endpoint/src/endpoint/engine/responses.py:57`, `endpoint/src/endpoint/engine/responses.py:147`. `plain_model`, lines 54 and 57; `decode_body`, line 147
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three changes pass the whole suite. `Alias | None` could stop being read as its alias. On 3.12, `Optional[bytes]` could stop being read as `bytes`. The adapter could be given the type without `None`, so a `null` body would raise.

### Evidence

Mutations 2, 3 and 14 below survived the full `tests` folder (mutation 3 also on 3.12).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 57 | `return open_alias(members[0]) if len(members) == 1 else opened` to `return members[0] if len(members) == 1 else opened` | full `tests` | survived | engine.responses-01 |
| 3 | 54 | `if get_origin(opened) not in (Union, UnionType):` to `if get_origin(opened) is not UnionType:` | full `tests` | survived (3.14 and 3.12) | engine.responses-01 |
| 14 | 147 | `return runtime.adapter.decode(response.content, model)` to `return runtime.adapter.decode(response.content, plain)` | full `tests` | survived | engine.responses-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/responses.py:53-58`:

```python
    opened = open_alias(model)
    if get_origin(opened) not in (Union, UnionType):
        return opened
    members = [item for item in get_args(opened) if item is not NoneType]
    return open_alias(members[0]) if len(members) == 1 else opened

```

`endpoint/src/endpoint/engine/responses.py:146-148`:

```python
    if codec is None:
        return runtime.adapter.decode(response.content, model)

```

### Context

- **Callers:** `plain_model` is used at `endpoint/src/endpoint/engine/responses.py:43`, `endpoint/src/endpoint/engine/responses.py:69`, `endpoint/src/endpoint/engine/responses.py:130`, `endpoint/src/endpoint/operations/base.py:262`; `decode_body` is used at `endpoint/src/endpoint/engine/responses.py:102`, `endpoint/src/endpoint/engine/responses.py:137`, `endpoint/src/endpoint/operations/results.py:60`. Found by searching for the name.
- **Related findings:** engine.bodies-03.

### Fix

Add the tests. No source change.

**Trade-offs and behavior changes:**

None: tests only. All pass on the unchanged source on 3.12 and 3.14.

### Test

With `client` as in engine.bodies-03. The `Optional` case fails under mutation 3 on 3.12 only:

      type Raw = bytes

      @pytest.mark.parametrize("model", [Raw | None, Optional[bytes]])
      def test_an_optional_body_type_is_opened(model):
          api, _ = client(Route("GET", "/api/x", 200, b"abc"))
          assert api.request("GET", "/x", model) == b"abc"

      def test_the_adapter_sees_the_whole_declared_type():
          api, _ = client(Route("GET", "/api/x", 200, b"null"))
          assert api.request("GET", "/x", dict | None) is None

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- all three mutants pass the full suite, the `Optional` one on 3.12 as well as 3.14, and the tests fail on each; the `Optional` case catches its mutant on 3.12 only, as stated

## Considered

- An empty body gives `None` even where the model does not allow it. The docstring says so.
- A stream is returned without a status check in `decode_result`. `open_attempts` reads a rejected stream, so it arrives as a `Response`.
- `(Union, UnionType)` looks redundant on 3.14, where they are one type. It is needed on 3.12, which is supported.
- `check_response` does not look inside `Result[Result]`. Nobody writes it.

Every mutation tried is in `../original/modules/engine.responses.md`.

## Minor

- none

## Unproven

- none
