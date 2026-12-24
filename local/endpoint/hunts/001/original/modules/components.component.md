# components.component
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## components.component-01: A component's own `request` is barely tested
- Verdict:   confirmed -- both modes: every dropped argument passes the full `tests` folder and fails the test, as does the awaited error map
- Final severity: low
- Where:     `SyncComponent.request`, lines 90-95; the same lines of `AsyncComponent.request`
- Type:      test
- Severity:  low
- Problem:   Nothing checks that `request` on a component sends `params`, `headers`, `body`, `media_type` or `options`. Dropping any of them passes the suite, in both modes. The awaited one can also lose its error map.
- Evidence:  Mutation rows 2-6 here, and rows 2-7 of components.async_component.
- Fix:       Add to `tests`. It covers both modes. These tests are in one new file. On the unchanged source they pass on 3.12 and 3.14, and ruff passes. Each mutation below was run against them and fails.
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
- Trade-off: None. A test only; checked it passes with no source change.
- Test:      The test above.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Python 3.14, whole `tests` folder, `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 91 | `path_params` not passed on | `tests` | caught |  |
| 2 | 91 | `params` not passed on | `tests` | survived | component-01 |
| 3 | 91 | `headers` not passed on | `tests` | survived | component-01 |
| 4 | 91 | `body` not passed on | `tests` | survived | component-01 |
| 5 | 92 | `media_type` replaced by JSON | `tests` | survived | component-01 |
| 6 | 92 | `options` not passed on | `tests` | survived | component-01 |
| 7 | 95 | `decode_result` gets no error map | `tests` | caught |  |

## Considered and kept
- `request` repeats between the two modes, docstring included. Known: components are written per mode (I-034).
- A path with a query, such as `"?page=2"`, gets a slash before it. messages.addresses owns this.

## Unproven
None.
