# Module: components.component

- Stage: verified
- File: endpoint/src/endpoint/components/component.py

## components.component-01: A component's own `request` is barely tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/components/component.py:90-95`. `SyncComponent.request`, lines 90-95; the same lines of `AsyncComponent.request`
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Nothing checks that `request` on a component sends `params`, `headers`, `body`, `media_type` or `options`. Dropping any of them passes the suite, in both modes. The awaited one can also lose its error map.

### Evidence

Mutation rows 2-6 here, and rows 2-7 of components.async_component.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 91 | `params` not passed on | `tests` | survived | component-01 |
| 3 | 91 | `headers` not passed on | `tests` | survived | component-01 |
| 4 | 91 | `body` not passed on | `tests` | survived | component-01 |
| 5 | 92 | `media_type` replaced by JSON | `tests` | survived | component-01 |
| 6 | 92 | `options` not passed on | `tests` | survived | component-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/components/component.py:89-95`:

```python
        """
        runtime, call, errors = self._direct_call(
            method, path, response, path_params, params, headers, body,
            media_type, options,
        )
        reply = run_sync(runtime, call)
        return decode_result(runtime, reply, response, errors)
```

### Context

- **Callers:** `SyncComponent` is used at `endpoint/src/endpoint/components/namespace.py:11`, `endpoint/src/endpoint/components/resource.py:11`, `endpoint/src/endpoint/mounts/mount.py:214`, `endpoint/src/endpoint/operations/blocking.py:38`, `endpoint/src/endpoint/operations/declared.py:40`, `endpoint/src/endpoint/operations/declared.py:57`; `AsyncComponent` is used at `endpoint/src/endpoint/components/async_namespace.py:11`, `endpoint/src/endpoint/components/async_resource.py:11`, `endpoint/src/endpoint/mounts/mount.py:213`, `endpoint/src/endpoint/mounts/mount.py:214`, `endpoint/src/endpoint/operations/awaited.py:38`, `endpoint/src/endpoint/operations/base.py:261`, `endpoint/src/endpoint/operations/declarator.py:25`, `endpoint/src/endpoint/operations/declared.py:53` and 1 more places. Found by searching for the name.

### Fix

Add to `tests`. It covers both modes. These tests are in one new file. On the unchanged source they pass on 3.12 and 3.14, and ruff passes. Each mutation below was run against them and fails.
```python
import asyncio

@pytest.mark.parametrize("base, kind", [
    (Client, Namespace), (AsyncClient, AsyncNamespace),
])
def test_a_components_own_request_sends_what_it_is_given(base, kind):
    class Items(kind):
        PATH   = "/items"
        ERRORS = {404: Missing}

    def items(self) -> Items: ...
    items.__annotations__ = {"return": Items}

    mock      = MockTransport if base is Client else AsyncMockTransport
    transport = mock([Route.json("POST", "/items/x", {}, 404)])
    api       = type("Api", (base,), {
        "HOST": "https://api.test", "IDEMPOTENCY_HEADER": "Idempotency-Key",
        "items": namespace()(items),
    })(transport=transport)

    def send():
        return api.items.request(
            "POST", "/x", dict, params={"q": 1}, headers={"X-Trace": "t"},
            body={"a": 1}, media_type="application/x-www-form-urlencoded",
            options=RequestOptions(idempotency_key="k"),
        )

    with pytest.raises(Missing):
        send() if base is Client else asyncio.run(send())
    sent = transport.last
    assert sent.url == "https://api.test/items/x"
    assert sent.query == (("q", "1"),)
    assert sent.headers["X-Trace"] == "t"
    assert sent.headers["Idempotency-Key"] == "k"
    assert sent.content == b"a=1"
```
`Missing` is any subclass of `NotFoundError`.

**Trade-offs and behavior changes:**

None. A test only; checked it passes with no source change.

### Test

The test above.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- both modes: every dropped argument passes the full `tests` folder and fails the test, as does the awaited error map

## Considered

- `request` repeats between the two modes, docstring included. Known: components are written per mode (I-034).
- A path with a query, such as `"?page=2"`, gets a slash before it. messages.addresses owns this.

Every mutation tried is in `../original/modules/components.component.md`.

## Minor

- none

## Unproven

- none
